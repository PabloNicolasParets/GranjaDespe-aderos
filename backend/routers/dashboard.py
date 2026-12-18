from fastapi import APIRouter

from config import ANIMAL_CATEGORIES, CATEGORIES
from repositories import database
from services.dashboard import get_dashboard


router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/dashboard")
def dashboard():
    with database() as db:
        return get_dashboard(db)


@router.get("/categories")
def get_categories() -> list[str]:
    return ANIMAL_CATEGORIES


@router.get("/food-categories")
def get_food_categories() -> list[str]:
    return CATEGORIES + ["Amamantando"]
