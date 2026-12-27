from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import get_gemini_api_key, get_gemini_embedding_model

MAX_FILE_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
CHUNK_SIZE = 1100
CHUNK_OVERLAP = 160


class RagError(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise RagError("Formato no permitido. Subí archivos PDF, TXT o Markdown.")
    if len(data) > MAX_FILE_BYTES:
        raise RagError("El archivo supera el límite de 10 MB.")
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise RagError("No se pudo leer el PDF. Verificá que no esté dañado o protegido.") from exc
    else:
        text = data.decode("utf-8-sig", errors="replace")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 30:
        raise RagError("El documento no contiene suficiente texto para indexar.")
    return text


def split_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = text.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks


def _embed(text: str) -> list[float] | None:
    key = get_gemini_api_key()
    if not key:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=key)
        result = client.models.embed_content(model=get_gemini_embedding_model(), contents=text)
        values = getattr(result, "embeddings", None) or []
        if not values:
            return None
        vector = getattr(values[0], "values", None)
        return [float(value) for value in vector] if vector else None
    except Exception:
        return None


def index_document(db: sqlite3.Connection, filename: str, content_type: str, data: bytes) -> dict[str, Any]:
    text = extract_text(filename, data)
    digest = hashlib.sha256(data).hexdigest()
    existing = db.execute("SELECT id FROM rag_documents WHERE content_hash = ?", (digest,)).fetchone()
    if existing:
        raise RagError("Este documento ya fue cargado.")
    now = datetime.now(timezone.utc).isoformat()
    cursor = db.execute(
        "INSERT INTO rag_documents (filename, content_type, content_hash, created_at) VALUES (?, ?, ?, ?)",
        (Path(filename).name, content_type or "application/octet-stream", digest, now),
    )
    document_id = cursor.lastrowid
    chunks = split_chunks(text)
    for index, chunk in enumerate(chunks):
        vector = _embed(chunk)
        db.execute(
            "INSERT INTO rag_chunks (document_id, chunk_index, content, embedding) VALUES (?, ?, ?, ?)",
            (document_id, index, chunk, json.dumps(vector) if vector else None),
        )
    return {"id": document_id, "filename": Path(filename).name, "chunks_count": len(chunks), "created_at": now}


def list_documents(db: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = db.execute("""SELECT d.id, d.filename, d.content_type, d.created_at, COUNT(c.id) chunks_count
        FROM rag_documents d LEFT JOIN rag_chunks c ON c.document_id=d.id
        GROUP BY d.id ORDER BY d.created_at DESC""").fetchall()
    return [dict(row) for row in rows]


def delete_document(db: sqlite3.Connection, document_id: int) -> bool:
    cursor = db.execute("DELETE FROM rag_documents WHERE id = ?", (document_id,))
    return cursor.rowcount > 0


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    denominator = math.sqrt(sum(x*x for x in a)) * math.sqrt(sum(y*y for y in b))
    return sum(x*y for x, y in zip(a, b)) / denominator if denominator else 0.0


def retrieve(db: sqlite3.Connection, query: str, limit: int = 5) -> list[dict[str, Any]]:
    rows = db.execute("""SELECT c.content, c.embedding, d.filename, d.id document_id
        FROM rag_chunks c JOIN rag_documents d ON d.id=c.document_id""").fetchall()
    if not rows:
        return []
    query_vector = _embed(query)
    scored = []
    if query_vector:
        for row in rows:
            try:
                vector = json.loads(row["embedding"]) if row["embedding"] else None
                score = _cosine(query_vector, vector) if vector else 0.0
            except (ValueError, TypeError):
                score = 0.0
            if score > 0:
                scored.append((score, row))
    if not scored:
        terms = set(re.findall(r"[a-záéíóúñ0-9]{3,}", query.lower()))
        for row in rows:
            content_terms = set(re.findall(r"[a-záéíóúñ0-9]{3,}", row["content"].lower()))
            score = len(terms & content_terms) / max(1, len(terms))
            if score > 0:
                scored.append((score, row))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {"document_id": row["document_id"], "filename": row["filename"], "content": row["content"], "score": round(score, 4)}
        for score, row in scored[:limit]
    ]
