import os
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=False)

DATA_DIR = ROOT / "data"
DB_PATH = Path(os.environ.get("GRANJA_DB_PATH", DATA_DIR / "granja.db"))
TEMPLATE_PATH = Path(os.environ.get("GRANJA_TEMPLATE_PATH", DATA_DIR / "template.xlsx"))

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GEMINI_FALLBACK_MODEL = "gemini-3.5-flash-lite"


def get_gemini_api_key() -> str:
    return os.environ.get("GEMINI_API_KEY", "").strip()


def get_gemini_model() -> str:
    return os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL


def get_gemini_fallback_model() -> str:
    return os.environ.get("GEMINI_FALLBACK_MODEL", DEFAULT_GEMINI_FALLBACK_MODEL).strip()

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


def get_gemini_embedding_model() -> str:
    return os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
