import sqlite3

from fastapi import APIRouter, HTTPException, Query

from models import AnimalCreate, AnimalUpdate, EventCreate, WeightCreate
from repositories import database
from services import animals
from services.errors import InvalidOperationError, NotFoundError


router = APIRouter(prefix="/api/animals", tags=["animals"])


@router.get("")
def list_animals(
    category: str | None = None,
    status: str | None = None,
    search: str | None = Query(default=None, max_length=100),
):
    with database() as db:
        return animals.list_animals(db, category, status, search)


@router.post("", status_code=201)
def create_animal(payload: AnimalCreate):
    try:
        with database() as db:
            return animals.create_animal(db, payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un animal con esa identificación.",
        ) from exc


@router.patch("/{animal_id}")
def update_animal(animal_id: int, payload: AnimalUpdate):
    try:
        with database() as db:
            return animals.update_animal(db, animal_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail="Animal no encontrado.") from exc
    except InvalidOperationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un animal con esa identificación.",
        ) from exc


@router.post("/{animal_id}/weights", status_code=201)
def add_weight(animal_id: int, payload: WeightCreate):
    try:
        with database() as db:
            return animals.add_weight(db, animal_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail="Animal no encontrado.") from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un pesaje de este animal en esa fecha.",
        ) from exc


@router.post("/{animal_id}/events", status_code=201)
def add_event(animal_id: int, payload: EventCreate):
    try:
        with database() as db:
            return animals.add_event(db, animal_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail="Animal no encontrado.") from exc
