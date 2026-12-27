from fastapi import APIRouter, File, HTTPException, UploadFile

from models import AiQuestionRequest, AiStatusResponse, AiTextResponse
from repositories import database
from services import rag
from services import ai


router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/status", response_model=AiStatusResponse)
def ai_status():
    return ai.get_ai_status()


@router.post("/insights", response_model=AiTextResponse)
def ai_insights():
    try:
        with database() as db:
            return ai.generate_dashboard_insights(db)
    except ai.AiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ai.AiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/ask", response_model=AiTextResponse)
def ai_ask(payload: AiQuestionRequest):
    try:
        with database() as db:
            return ai.answer_farm_question(db, payload.question)
    except ai.AiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ai.AiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/documents")
def rag_documents():
    with database() as db:
        return {"documents": rag.list_documents(db)}


@router.post("/documents", status_code=201)
async def upload_rag_document(file: UploadFile = File(...)):
    data = await file.read(rag.MAX_FILE_BYTES + 1)
    try:
        with database() as db:
            result = rag.index_document(db, file.filename or "document.txt", file.content_type or "application/octet-stream", data)
            return result
    except rag.RagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/documents/{document_id}", status_code=204)
def remove_rag_document(document_id: int):
    with database() as db:
        if not rag.delete_document(db, document_id):
            raise HTTPException(status_code=404, detail="Documento no encontrado.")
