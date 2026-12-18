import sqlite3
from datetime import date, timedelta
from typing import Any

from models import FoodCreate, FoodUpdate
from repositories import FoodRepository
from services.errors import InvalidOperationError, NotFoundError


def food_details(db: sqlite3.Connection, food: sqlite3.Row) -> dict[str, Any]:
    repository = FoodRepository(db)
    tracked_count = (
        repository.active_animal_count(food["category"]) if food["category"] else 0
    )
    active_count = tracked_count + food["untracked_animals"]
    total_stock = food["bags"] * food["kg_per_bag"]
    daily_consumption = active_count * food["consumption_per_animal_day"]
    days = total_stock / daily_consumption if daily_consumption else None
    return {
        **dict(food),
        "active_animals": active_count,
        "total_stock_kg": total_stock,
        "daily_consumption_kg": daily_consumption,
        "autonomy_days": days,
        "estimated_depletion": (
            (date.today() + timedelta(days=int(days))).isoformat()
            if days is not None
            else None
        ),
        "stock_status": (
            "SIN CONSUMO" if not daily_consumption else
            "COMPRAR URGENTE" if days < 3 else
            "STOCK BAJO" if days < 10 else "OK"
        ),
    }


def list_foods(db: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        food_details(db, food)
        for food in FoodRepository(db).list()
    ]


def create_food(db: sqlite3.Connection, payload: FoodCreate) -> dict[str, Any]:
    repository = FoodRepository(db)
    food_id = repository.create({
        "name": payload.name.strip(),
        "category": payload.category.strip(),
        "bags": payload.bags,
        "kg_per_bag": payload.kg_per_bag,
        "consumption_per_animal_day": payload.consumption_per_animal_day,
        "untracked_animals": payload.untracked_animals,
    })
    return food_details(db, repository.get(food_id))


def update_food(
    db: sqlite3.Connection, food_id: int, payload: FoodUpdate
) -> dict[str, Any]:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise InvalidOperationError("No hay cambios para guardar.")
    for key in ("name", "category"):
        if key in values and isinstance(values[key], str):
            values[key] = values[key].strip()

    repository = FoodRepository(db)
    if repository.update(food_id, values) == 0:
        raise NotFoundError("food")
    return food_details(db, repository.get(food_id))
