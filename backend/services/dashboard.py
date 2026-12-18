import sqlite3
from typing import Any

from config import SHEET_CATEGORIES
from repositories import AnimalRepository, FoodRepository
from services.animals import animal_details
from services.foods import food_details


OBJECTIVES = {
    "Servicio-Gestación": 160,
    "Maternidad y Lactancia": 7,
    "Iniciación": 22,
    "Desarrollo": 65,
    "Terminación": 105,
}


def get_dashboard(db: sqlite3.Connection) -> dict[str, Any]:
    animal_repository = AnimalRepository(db)
    animals = animal_repository.list()
    active = [animal for animal in animals if animal["status"] == "Activo"]
    details = [animal_details(db, animal) for animal in active]
    weighted = [
        animal["latest_weight"]
        for animal in details
        if animal["latest_weight"] is not None
    ]
    gains = [
        animal["average_daily_gain"]
        for animal in details
        if animal["average_daily_gain"] is not None
    ]
    categories = []
    for category in [*SHEET_CATEGORIES.values(), "Otros animales"]:
        members = [animal for animal in active if animal["category"] == category]
        member_details = [animal_details(db, animal) for animal in members]
        weights = [
            animal["latest_weight"]
            for animal in member_details
            if animal["latest_weight"] is not None
        ]
        category_gains = [
            animal["average_daily_gain"]
            for animal in member_details
            if animal["average_daily_gain"] is not None
        ]
        inactive = sum(
            1
            for animal in animals
            if animal["category"] == category and animal["status"] == "Inactivo"
        )
        exits = animal_repository.count_events(category, ("Faena", "Venta"))
        categories.append({
            "category": category,
            "active_animals": len(members),
            "average_weight": sum(weights) / len(weights) if weights else 0,
            "target_weight": OBJECTIVES.get(category, 0),
            "average_daily_gain": (
                sum(category_gains) / len(category_gains) if category_gains else 0
            ),
            "max_weight": max(weights) if weights else 0,
            "deaths_or_losses": inactive,
            "exits": exits,
        })
    food_repository = FoodRepository(db)
    foods = [
        food_details(db, food)
        for food in food_repository.list_for_dashboard()
    ]
    autonomies = [
        food["autonomy_days"]
        for food in foods
        if food["daily_consumption_kg"] > 0 and food["autonomy_days"] is not None
    ]
    return {
        "active_animals": len(active),
        "average_weight": sum(weighted) / len(weighted) if weighted else 0,
        "average_daily_gain": sum(gains) / len(gains) if gains else 0,
        "minimum_food_autonomy_days": min(autonomies) if autonomies else 0,
        "categories": categories,
        "food_alerts": [
            food
            for food in foods
            if food["stock_status"] in {"STOCK BAJO", "COMPRAR URGENTE"}
        ],
    }
