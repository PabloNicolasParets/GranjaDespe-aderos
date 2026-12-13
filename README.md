# Granja Oberlin | Gestión

Aplicación local de gestión productiva para cerdos y otros animales, basada en la planilla de Granja Oberlin. Incluye tablero, fichas individuales, pesajes, eventos, inventario de alimentos y exportación al formato Excel de referencia.

## Requisitos

- Python 3.10 o superior
- Node.js 18 o superior

## Puesta en marcha

En una terminal, iniciar la API:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

En otra terminal, iniciar la interfaz:

```powershell
cd frontend
npm install
npm run dev
```

Abrir la dirección local indicada por Vite (habitualmente `http://localhost:5173`). La API ofrece documentación interactiva en `http://localhost:8000/docs`.

La primera ejecución importa los animales, pesajes, eventos y alimentos de `backend/data/template.xlsx` a SQLite. Las ejecuciones siguientes conservan la base local `backend/data/granja.db`; la importación inicial no sobrescribe los datos guardados. El botón **Exportar Excel** genera un libro actualizado a partir de la plantilla original.

## Configuración

Se pueden definir `GRANJA_DB_PATH` y `GRANJA_TEMPLATE_PATH` para cambiar la ubicación de la base o de la plantilla. La versión actual está pensada para uso local en una computadora de la granja; antes de publicarla en una red o en Internet, se debe agregar autenticación, permisos y una estrategia de copias de seguridad.
