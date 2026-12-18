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
