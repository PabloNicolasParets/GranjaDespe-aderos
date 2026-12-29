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

## AI Farm Copilot (Agentic RAG)

The `POST /api/ai/ask` endpoint now uses a two-stage, read-only agent flow:

1. The configured Gemini model selects up to five tools from a fixed allowlist.
2. The backend validates tool names and arguments, executes only approved read operations, and sends their results together with current farm context and retrieved RAG passages to the model for the final answer.

Available read-only tools:

- `get_farm_overview`: current herd, weight, GDP and feed alerts.
- `get_animal_details`: individual animal details (requires `identifier`).
- `get_weight_history`: an animal's weight history and calculated GDP (requires `identifier`).
- `get_food_inventory`: current feed inventory.
- `get_food_autonomy`: stock, daily consumption and estimated autonomy.
- `get_production_events`: recent production events (optional `limit`, 1–100).
- `calculate_category_gdp`: weight and GDP comparison by category.

The API response includes `tools_used` alongside `sources` and `retrieval_mode`. Tool execution is read-only: the Copilot cannot create, update or delete farm records. Unknown tools and missing required arguments are rejected. The model provider remains configurable through the existing Gemini environment variables; API credentials stay on the backend.
