# Granja Oberlin — Farm Management System

A local-first livestock and farm management application built to support the day-to-day operations of Granja Oberlin. The system combines a Python API with a React interface and provides tools for managing animal records, weighing history, operational events, feed inventory, and Excel-based data exchange.

## Key Features

- **Farm dashboard:** View operational information from the livestock management system.
- **Animal records:** Maintain individual records for pigs and other animals.
- **Weight tracking:** Record and review animal weighing history.
- **Operational events:** Track events associated with farm animals and operations.
- **Feed inventory:** Manage feed-related inventory information.
- **Excel integration:** Import initial data from an Excel template and export an updated workbook using the reference format.
- **Persistent local storage:** Store application data in SQLite between runs.

## Technology Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn
- **Frontend:** React 18, JavaScript, Vite
- **Database:** SQLite
- **Spreadsheet processing:** OpenPyXL
- **AI integration dependency:** Google Gen AI SDK

## Architecture

The project is organized into two main components:

- `backend/` — Python API and application data services.
- `frontend/` — React single-page application powered by Vite.

The application is designed for local use on a farm computer. The backend exposes interactive API documentation through FastAPI.

## Getting Started

### Requirements

- Python 3.10 or later
- Node.js 18 or later
- npm

### 1. Start the backend

From the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

The API is available at [http://localhost:8000](http://localhost:8000).

Interactive API documentation:

[http://localhost:8000/docs](http://localhost:8000/docs)

### 2. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (usually [http://localhost:5173](http://localhost:5173)).

## Data Import and Export

On the first run, the application imports animals, weighing records, events, and feed data from:

```text
backend/data/template.xlsx
```

The imported data is stored in the local SQLite database:

```text
backend/data/granja.db
```

Subsequent runs reuse the existing database and do not overwrite saved records during the initial import process.

Use the **Export Excel** feature to generate an updated workbook based on the original template.

### Configuration

The following environment variables can be used to customize local file locations:

- `GRANJA_DB_PATH` — database file path.
- `GRANJA_TEMPLATE_PATH` — Excel template path.

## Deployment Considerations

The current version is intended for local use on a farm computer. Before exposing the application on a network or the public Internet, implement authentication, authorization, and a reliable backup strategy.

## Engineering Highlights

This project demonstrates practical full-stack development, API design, data persistence, spreadsheet interoperability, and the modernization of an operational workflow through custom software.

## Author

**Pablo Nicolas Parets** — [GitHub Profile](https://github.com/PabloNicolasParets)

## RAG knowledge assistant

The AI assistant supports hybrid retrieval over current farm data (SQLite) and uploaded technical documents. Upload PDF, TXT, and Markdown files from **AI Assistant → Knowledge Library**. Documents are extracted, split into overlapping chunks, and stored in SQLite. When `GEMINI_API_KEY` is configured, the backend generates Gemini embeddings (`GEMINI_EMBEDDING_MODEL`, default `gemini-embedding-001`) and ranks chunks with cosine similarity. If embeddings are unavailable, a lexical retrieval fallback is used. Retrieved document names are returned as answer sources.

Uploads are limited to 10 MB per file. Supported formats: `.pdf`, `.txt`, `.md`. Configure `GEMINI_API_KEY` in `backend/.env`; embedding calls use the same key. The assistant treats SQLite operational data as authoritative for current counts and measurements, and documents as supporting technical context.
