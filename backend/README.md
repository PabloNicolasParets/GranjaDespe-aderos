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
en `http://localhost:8000/docs`. La base SQLite y la plantilla Excel se guardan en
`backend/data`. Al primer inicio se importan los registros actuales de la plantilla.
