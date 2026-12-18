import os
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DB_PATH = Path(os.environ.get("GRANJA_DB_PATH", DATA_DIR / "granja.db"))
TEMPLATE_PATH = Path(os.environ.get("GRANJA_TEMPLATE_PATH", DATA_DIR / "template.xlsx"))

CATEGORIES = [
    "Servicio-Gestación",
    "Maternidad y Lactancia",
    "Iniciación",
    "Desarrollo",
    "Terminación",
    "Otros animales",
    "Uso general",
    "Forraje",
]
ANIMAL_CATEGORIES = CATEGORIES[:6]
SHEET_CATEGORIES = {
    "Servicio-Gestacion": "Servicio-Gestación",
    "Maternidad y Lactancia": "Maternidad y Lactancia",
    "Iniciacion": "Iniciación",
    "Desarrollo": "Desarrollo",
    "Terminacion": "Terminación",
}
INACTIVE_EVENTS = {"Muerto", "Muerte", "Faena", "Baja", "Abigeato", "Venta"}
