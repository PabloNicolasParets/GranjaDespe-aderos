# Granja Moviendo Montañas — AI-Powered Farm Management System

Granja Moviendo Montañas is a local-first farm and livestock management application built for the day-to-day operation of a pig farm. It combines a **Python/FastAPI backend**, a **React interface**, **SQLite persistence**, Excel data exchange, and a **Gemini-powered AI assistant with hybrid Retrieval-Augmented Generation (RAG)**.

The AI assistant can answer questions using two complementary knowledge sources: current operational records stored in the farm database and technical information indexed from documents uploaded by the user. This makes the project a practical example of full-stack development and applied AI engineering.

## Features

### Farm operations

- **Farm dashboard:** Review current farm indicators and operational status.
- **Animal management:** Maintain animal records and their associated information.
- **Weight tracking:** Store and review weighing history.
- **Operational events:** Track events associated with animals and farm operations.
- **Feed inventory:** Manage feed stock and related operational information.
- **Excel import/export:** Import the initial farm data from the workbook template and export updated data in the reference format.
- **Persistent storage:** Keep application records in SQLite between runs.

### AI assistant and hybrid RAG

- **Natural-language farm assistant:** Ask questions in Spanish about the farm and its current operation.
- **AI Farm Copilot (Agentic RAG):** A two-stage agent flow plans and executes up to five approved read-only tools before generating the answer.
- **Tool-assisted farm analysis:** Query herd overview, individual animals, weight history, feed inventory, feed autonomy, production events, and category GDP through a fixed backend allowlist.
- **Transparent tool usage:** The API returns `tools_used`, and the interface shows which farm tools were consulted.
- **Live operational context:** Retrieve current dashboard, animal, weight, event, and feed information from SQLite when preparing an answer.
- **Document knowledge base:** Upload technical and operational documents through the React interface.
- **Supported document formats:** PDF, TXT, and Markdown (`.md`), with a maximum upload size of 10 MB per file.
- **Text extraction and chunking:** Extract document text and split it into chunks of approximately 1,100 characters with 160-character overlap.
- **Semantic retrieval:** Generate document and query embeddings with Gemini and rank matching chunks using cosine similarity.
- **Lexical fallback:** Use keyword-overlap retrieval when embeddings are unavailable or do not produce usable matches.
- **Source attribution:** Include the retrieved document names and relevance scores in the assistant response metadata; the UI displays the source documents.
- **Knowledge-base management:** List indexed documents, see their chunk counts, upload new documents, and delete documents with their indexed chunks.
- **Duplicate protection:** Reject a document when its content hash has already been indexed.
- **Read-only AI workflow:** Tool calls are validated against a fixed allowlist and execute read operations only; the Copilot cannot create, update, or delete farm records.
- **Model fallback:** Configure a primary Gemini generation model and a fallback model for temporary model unavailability.

**Retrieval responsibilities:** SQLite operational data is the source of truth for current quantities, weights, and stock. Retrieved documents provide supporting technical and procedural context. The assistant is instructed to disclose when the available sources are insufficient and not to present technical or health-related suggestions as a veterinary diagnosis.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, JavaScript, Vite, Lucide React |
| Backend | Python 3.10+, FastAPI, Uvicorn |
| Operational database | SQLite |
| Document extraction | pypdf (PDF), Python text decoding (TXT/Markdown) |
| RAG and embeddings | Gemini Embedding API, cosine similarity, lexical fallback |
| LLM | Google Gemini via the Google Gen AI SDK |
| Spreadsheet processing | OpenPyXL |
| Tests | pytest, FastAPI TestClient |

## Architecture

```text
React frontend
  ├── Farm dashboard and management screens
  └── AI assistant
        ├── Chat, retrieved-source display, and tools-used panel
        └── Knowledge library (upload / list / delete)
                 |
                 v
FastAPI backend
  ├── Farm operation API
  ├── AI endpoints
  ├── AI Farm Copilot tool layer (read-only allowlist)
  └── RAG service
        ├── Document text extraction
        ├── Chunking and overlap
        ├── Gemini embeddings (when configured)
        ├── Similarity retrieval / lexical fallback
        └── Retrieved document context
                 |
        ┌────────┴─────────┐
        v                  v
   SQLite records     SQLite RAG tables
   farm operations    documents and chunks
        └────────┬─────────┘
                 v
           Gemini API
       answer generation
```

The application is organized as follows:

```text
backend/
  app.py                  # FastAPI application setup
  main.py                 # Application entry point
  config.py               # Environment-based configuration
  models.py               # API models
  repositories.py         # SQLite connection and schema
  routers/                # API route modules
  services/
    ai.py                 # Farm context and Gemini responses
    rag.py                # Extraction, chunking, indexing, retrieval
    ...                   # Farm operation services
  tests/                  # Backend automated tests
  data/
    template.xlsx         # Initial workbook template
frontend/
  src/
    App.jsx
    AiAssistant.jsx       # AI chat and knowledge library UI
    ...
```

## Getting started

### Prerequisites

- Python 3.10 or later
- Node.js 18 or later and npm
- A Google AI Studio API key to use Gemini generation and semantic embeddings

### 1. Configure the backend

From the repository root, open PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set your Gemini API key:

```dotenv
GEMINI_API_KEY=your_google_ai_studio_api_key
GEMINI_MODEL=gemini-3.8-flash
GEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
```

Keep `.env` private and never commit your API key. The key is read by the backend and must not be exposed in frontend code.

Start the API from the `backend/` directory:

```powershell
uvicorn main:app --reload
```

The API is available at [http://localhost:8000](http://localhost:8000). Interactive documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

### 2. Start the frontend

Open a second terminal from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (usually [http://localhost:5173](http://localhost:5173)).

### 3. Use the RAG knowledge library

1. Open the **AI Assistant** section in the application.
2. Find **Knowledge Library**.
3. Upload a PDF, TXT, or Markdown document (up to 10 MB).
4. Wait for indexing to finish; the interface reports how many chunks were created.
5. Ask the assistant a question related to the farm or the uploaded material.
6. Review the document sources displayed with the assistant's answer.

The backend stores document metadata, extracted text chunks, and available embeddings in SQLite. It does not need a separate vector database service.

## Configuration

Environment variables are read from `backend/.env`.

| Variable | Purpose | Default / behavior |
|---|---|---|
| `GEMINI_API_KEY` | API key for Gemini generation and embeddings | Required for AI generation and semantic embeddings |
| `GEMINI_MODEL` | Primary answer-generation model | `gemini-3.8-flash` |
| `GEMINI_FALLBACK_MODEL` | Generation fallback model | `gemini-3.5-flash-lite` |
| `GEMINI_EMBEDDING_MODEL` | Embedding model used for RAG | `gemini-embedding-001` |
| `GRANJA_DB_PATH` | SQLite database location | `backend/data/granja.db` |
| `GRANJA_TEMPLATE_PATH` | Excel template location | `backend/data/template.xlsx` |

If the Gemini key is not configured, document retrieval can use the lexical fallback, but the AI assistant cannot generate Gemini answers. If embedding requests fail or no usable semantic matches are found, retrieval falls back to keyword matching.

## AI Farm Copilot tools

For `POST /api/ai/ask`, the assistant first plans tool calls with the configured Gemini model. The backend validates the proposed calls and executes only tools in this allowlist, then combines their results with live farm context and retrieved document passages to produce the final answer.

| Tool | Purpose | Required arguments |
|---|---|---|
| `get_farm_overview` | Current herd, weight, GDP, and feed alerts | None |
| `get_animal_details` | Details for an individual animal | `identifier` |
| `get_weight_history` | Animal weighing history and calculated GDP | `identifier` |
| `get_food_inventory` | Current feed inventory | None |
| `get_food_autonomy` | Stock, daily consumption, and estimated autonomy | None |
| `get_production_events` | Recent production events | Optional `limit` (1–100) |
| `calculate_category_gdp` | Weight and GDP comparison by category | None |

Tool execution is strictly read-only. Unknown tools and missing required arguments are rejected. The response includes `tools_used`, `sources`, and `retrieval_mode`; the frontend displays the tools and document sources used to prepare the answer. If tool planning returns no valid calls, the assistant can still answer using the available live context and RAG retrieval.

## API overview

The AI routes are grouped under `/api/ai`:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/ai/status` | Check whether Gemini is configured and report the selected model |
| `POST` | `/api/ai/insights` | Generate dashboard insights from current farm data |
| `POST` | `/api/ai/ask` | Ask a question using current operational context, read-only Copilot tools, and retrieved document chunks; returns `tools_used`, `sources`, and `retrieval_mode` |
| `GET` | `/api/ai/documents` | List indexed documents and their chunk counts |
| `POST` | `/api/ai/documents` | Upload and index a PDF, TXT, or Markdown document (`multipart/form-data`, field `file`) |
| `DELETE` | `/api/ai/documents/{document_id}` | Delete a document and its indexed chunks |

## Data import and export

On first run, the application imports animals, weighing records, events, and feed data from:

```text
backend/data/template.xlsx
```

Operational records and RAG metadata/chunks are stored in:

```text
backend/data/granja.db
```

Subsequent runs reuse the existing database. Use the **Export Excel** feature to generate an updated workbook based on the original template.

## Running tests

From the repository root:

```powershell
cd backend
pip install -r requirements-dev.txt
pytest -q
```

To build the frontend production bundle:

```powershell
cd frontend
npm install
npm run build
```

## Current limitations and deployment notes

- PDF ingestion extracts embedded text; scanned/image-only PDFs are not OCR-processed and may not produce useful chunks.
- Only PDF, TXT, and Markdown files are accepted. Each upload is limited to 10 MB.
- Semantic embedding and answer generation depend on Gemini API availability, credentials, and quota. Lexical retrieval is the fallback for document search, not an offline LLM.
- Retrieval currently ranks document chunks in application code and stores vectors as JSON in SQLite; a dedicated vector database is not required for the current scale.
- The application is intended for local farm use. Before exposing it to a LAN or the public Internet, add authentication and authorization, configure HTTPS, establish database/document backups, and review upload and data-retention policies.
- Back up `backend/data/granja.db` regularly; it contains both operational data and the indexed knowledge base.

## Engineering highlights

This project demonstrates:

- Full-stack application development with React, Python, and FastAPI.
- REST API design and SQLite persistence.
- Excel import/export for an existing operational workflow.
- Applied RAG: document ingestion, text chunking, embeddings, semantic retrieval, lexical fallback, and source-aware LLM responses.
- Integration of structured operational data with unstructured technical knowledge.
- Automated backend testing and maintainable separation of routers, services, and repositories.

## Author

**Pablo Nicolas Parets** — [GitHub Profile](https://github.com/PabloNicolasParets)
