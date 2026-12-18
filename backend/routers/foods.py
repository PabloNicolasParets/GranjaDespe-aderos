import sqlite3

from fastapi import APIRouter, HTTPException

from models import FoodCreate, FoodUpdate
from repositories import database
from services import foods
from services.errors import InvalidOperationError, NotFoundError


router = APIRouter(prefix="/api/foods", tags=["foods"])


@router.get("")
def list_foods():
    with database() as db:
        return foods.list_foods(db)


@router.post("", status_code=201)
def create_food(payload: FoodCreate):
    try:
        with database() as db:
            return foods.create_food(db, payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un alimento con ese nombre.",
        ) from exc


@router.patch("/{food_id}")
def update_food(food_id: int, payload: FoodUpdate):
    try:
        with database() as db:
            return foods.update_food(db, food_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail="Alimento no encontrado.") from exc
    except InvalidOperationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un alimento con ese nombre.",
        ) from exc
