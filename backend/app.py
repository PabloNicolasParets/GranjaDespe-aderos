from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from repositories import initialize_database
from routers import animals, dashboard, export, foods


app = FastAPI(title="Granja Oberlin | Gestión", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(animals.router)
app.include_router(foods.router)
app.include_router(export.router)


@app.on_event("startup")
def startup() -> None:
    initialize_database()
