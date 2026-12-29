"""Allowlisted, read-only tools exposed to the Farm Copilot.

Every tool reads through existing domain services or parameterized SQL. No tool
can mutate farm records.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from services.animals import list_animals
from services.dashboard import get_dashboard
from services.foods import list_foods


def get_farm_overview(db: sqlite3.Connection) -> dict[str, Any]:
    dashboard = get_dashboard(db)
    foods = list_foods(db)
    return {
        "active_animals": dashboard["active_animals"],
        "average_weight_kg": round(dashboard["average_weight"], 2),
        "average_daily_gain_kg_day": round(dashboard["average_daily_gain"], 3),
        "minimum_food_autonomy_days": round(dashboard["minimum_food_autonomy_days"], 1),
        "categories": dashboard["categories"],
        "food_alerts": dashboard["food_alerts"],
        "foods_count": len(foods),
    }


def get_animal_details(db: sqlite3.Connection, identifier: str) -> dict[str, Any]:
    matches = list_animals(db, None, None, identifier.strip())
    animal = next((item for item in matches if item["identifier"].casefold() == identifier.strip().casefold()), None)
    if not animal:
        return {"found": False, "identifier": identifier}
    return {"found": True, "animal": animal}


def get_weight_history(db: sqlite3.Connection, identifier: str) -> dict[str, Any]:
    result = get_animal_details(db, identifier)
    if not result["found"]:
        return result
    animal = result["animal"]
    return {
        "identifier": animal["identifier"],
        "category": animal["category"],
        "weights": animal["weights"],
        "latest_weight_kg": animal["latest_weight"],
        "average_daily_gain_kg_day": animal["average_daily_gain"],
    }


def get_food_inventory(db: sqlite3.Connection) -> dict[str, Any]:
    return {"foods": list_foods(db)}


def get_food_autonomy(db: sqlite3.Connection) -> dict[str, Any]:
    foods = list_foods(db)
    return {
        "foods": [
            {
                "name": food["name"],
                "stock_kg": round(food["total_stock_kg"], 2),
                "daily_consumption_kg": round(food["daily_consumption_kg"], 2),
                "autonomy_days": round(food["autonomy_days"], 1) if food["autonomy_days"] is not None else None,
                "estimated_depletion": food["estimated_depletion"],
                "status": food["stock_status"],
            }
            for food in foods
        ]
    }


def get_production_events(db: sqlite3.Connection, limit: int = 30) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit), 100))
    rows = db.execute(
        """SELECT a.identifier, a.category, e.event_date, e.event_type, e.notes
           FROM events e JOIN animals a ON a.id = e.animal_id
           ORDER BY e.event_date DESC, e.id DESC LIMIT ?""",
        (safe_limit,),
    ).fetchall()
    return {"events": [dict(row) for row in rows]}


def calculate_category_gdp(db: sqlite3.Connection) -> dict[str, Any]:
    dashboard = get_dashboard(db)
    return {
        "categories": [
            {
                "category": item["category"],
                "active_animals": item["active_animals"],
                "average_daily_gain_kg_day": item["average_daily_gain"],
                "average_weight_kg": item["average_weight"],
                "target_weight_kg": item["target_weight"],
            }
            for item in dashboard["categories"]
        ]
    }


TOOL_DESCRIPTIONS = {
    "get_farm_overview": "Obtener un resumen actual del establecimiento: animales, pesos, GDP, autonomía y alertas.",
    "get_animal_details": "Consultar la ficha de un animal por identificador. Requiere identifier.",
    "get_weight_history": "Consultar pesajes históricos y GDP de un animal. Requiere identifier.",
    "get_food_inventory": "Consultar el inventario completo de alimentos.",
    "get_food_autonomy": "Consultar stock, consumo diario, autonomía y fecha estimada de agotamiento de alimentos.",
    "get_production_events": "Consultar eventos productivos recientes. Acepta limit opcional entre 1 y 100.",
    "calculate_category_gdp": "Comparar peso promedio y GDP por categoría.",
}


def execute_tool(db: sqlite3.Connection, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    args = arguments or {}
    if name == "get_farm_overview":
        return get_farm_overview(db)
    if name == "get_animal_details":
        identifier = str(args.get("identifier", "")).strip()
        if not identifier:
            raise ValueError("La herramienta requiere identifier.")
        return get_animal_details(db, identifier)
    if name == "get_weight_history":
        identifier = str(args.get("identifier", "")).strip()
        if not identifier:
            raise ValueError("La herramienta requiere identifier.")
        return get_weight_history(db, identifier)
    if name == "get_food_inventory":
        return get_food_inventory(db)
    if name == "get_food_autonomy":
        return get_food_autonomy(db)
    if name == "get_production_events":
        return get_production_events(db, args.get("limit", 30))
    if name == "calculate_category_gdp":
        return calculate_category_gdp(db)
    raise ValueError(f"Herramienta no permitida: {name}")
