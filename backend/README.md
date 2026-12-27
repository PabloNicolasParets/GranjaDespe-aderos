# Backend

Requiere Python 3.10 o superior.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

La API queda disponible en `http://localhost:8000` y la documentación interactiva
en `http://localhost:8000/docs`. `main.py` conserva el punto de entrada de Uvicorn;
las rutas HTTP están en `routers/`, la lógica de negocio y exportación en `services/`,
los esquemas de entrada en `models.py` y el acceso a SQLite en `repositories.py`.

La base SQLite y la plantilla Excel se guardan en `backend/data`. Al primer inicio
se importan los registros actuales de la plantilla.

## Pruebas

Desde `backend`, instalar las dependencias de desarrollo y ejecutar la suite:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Las pruebas usan una base SQLite temporal y no modifican los datos locales.

## Retrieval-Augmented Generation (RAG)

- `GET /api/ai/documents`: list indexed documents.
- `POST /api/ai/documents`: upload a PDF, TXT, or Markdown file as multipart field `file` (10 MB maximum).
- `DELETE /api/ai/documents/{id}`: delete a document and its chunks.
- `POST /api/ai/ask`: hybrid retrieval over live farm context and indexed document chunks; response includes `sources` and `retrieval_mode`.

Embeddings are generated with Gemini using `GEMINI_EMBEDDING_MODEL` (default `gemini-embedding-001`). Without an available embedding response, retrieval falls back to keyword overlap. Chunks and vectors are stored in the existing SQLite database.
