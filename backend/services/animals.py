import sqlite3
from datetime import date
from typing import Any

from models import AnimalCreate, AnimalUpdate, EventCreate, WeightCreate
from repositories import AnimalRepository
from services.errors import InvalidOperationError, NotFoundError


def animal_details(db: sqlite3.Connection, animal: sqlite3.Row) -> dict[str, Any]:
    repository = AnimalRepository(db)
    weights = repository.weights(animal["id"])
    events = repository.events(animal["id"])
    latest = weights[-1] if weights else None
    gdp = None
    if len(weights) >= 2:
        days = (
            date.fromisoformat(weights[-1]["weighed_on"])
            - date.fromisoformat(weights[0]["weighed_on"])
        ).days
        if days > 0:
            gdp = (weights[-1]["kg"] - weights[0]["kg"]) / days
    elif (
        animal["category"] == "Maternidad y Lactancia"
        and latest
        and animal["birth_date"]
    ):
        days = (
            date.fromisoformat(latest["weighed_on"])
            - date.fromisoformat(animal["birth_date"])
        ).days
        if days > 0:
            gdp = (latest["kg"] - 1.4) / days
    return {
        **dict(animal),
        "latest_weight": latest["kg"] if latest else None,
        "latest_weight_date": latest["weighed_on"] if latest else None,
        "average_daily_gain": gdp,
        "weights": [dict(weight) for weight in weights],
        "events": [dict(event) for event in events],
    }


def list_animals(
    db: sqlite3.Connection,
    category: str | None,
    status: str | None,
    search: str | None,
) -> list[dict[str, Any]]:
    return [
        animal_details(db, animal)
        for animal in AnimalRepository(db).list(category, status, search)
    ]


def create_animal(db: sqlite3.Connection, payload: AnimalCreate) -> dict[str, Any]:
    repository = AnimalRepository(db)
    animal_id = repository.create(
        payload.identifier.strip(),
        payload.category.strip(),
        payload.birth_date.isoformat() if payload.birth_date else None,
        payload.notes.strip(),
    )
    return animal_details(db, repository.get(animal_id))


def update_animal(
    db: sqlite3.Connection, animal_id: int, payload: AnimalUpdate
) -> dict[str, Any]:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise InvalidOperationError("No hay cambios para guardar.")
    if "birth_date" in values:
        values["birth_date"] = (
            values["birth_date"].isoformat() if values["birth_date"] else None
        )
    for key in ("identifier", "category", "notes"):
        if key in values and isinstance(values[key], str):
            values[key] = values[key].strip()

    repository = AnimalRepository(db)
    if repository.update(animal_id, values) == 0:
        raise NotFoundError("animal")
    return animal_details(db, repository.get(animal_id))


def add_weight(
    db: sqlite3.Connection, animal_id: int, payload: WeightCreate
) -> dict[str, Any]:
    repository = AnimalRepository(db)
    animal = repository.get(animal_id)
    if not animal:
        raise NotFoundError("animal")
    repository.add_weight(animal_id, payload.weighed_on.isoformat(), payload.kg)
    return animal_details(db, repository.get(animal_id))


def add_event(
    db: sqlite3.Connection, animal_id: int, payload: EventCreate
) -> dict[str, Any]:
    repository = AnimalRepository(db)
    animal = repository.get(animal_id)
    if not animal:
        raise NotFoundError("animal")
    repository.add_event(
        animal_id,
        payload.event_date.isoformat(),
        payload.event_type.strip(),
        payload.notes.strip(),
    )
    return animal_details(db, repository.get(animal_id))
