from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openpyxl import load_workbook
from pydantic import BaseModel, Field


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

app = FastAPI(title="Granja Oberlin | Gestión", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def database():
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    with database() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS animals (
                id INTEGER PRIMARY KEY,
                identifier TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL,
                birth_date TEXT,
                status TEXT NOT NULL DEFAULT 'Activo',
                notes TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS weights (
                id INTEGER PRIMARY KEY,
                animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
                weighed_on TEXT NOT NULL,
                kg REAL NOT NULL CHECK (kg > 0),
                UNIQUE(animal_id, weighed_on)
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
                event_date TEXT NOT NULL,
                event_type TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS foods (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL DEFAULT '',
                bags REAL NOT NULL DEFAULT 0 CHECK (bags >= 0),
                kg_per_bag REAL NOT NULL DEFAULT 0 CHECK (kg_per_bag >= 0),
                consumption_per_animal_day REAL NOT NULL DEFAULT 0
                    CHECK (consumption_per_animal_day >= 0),
                untracked_animals INTEGER NOT NULL DEFAULT 0 CHECK (untracked_animals >= 0)
            );
            """
        )
        food_columns = {
            row["name"] for row in db.execute("PRAGMA table_info(foods)")
        }
        if "untracked_animals" not in food_columns:
            db.execute(
                "ALTER TABLE foods ADD COLUMN untracked_animals INTEGER NOT NULL DEFAULT 0"
            )
        if db.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 0:
            seed_from_workbook(db)


def as_date(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value:
        return str(value)[:10]
    return None


def seed_from_workbook(db: sqlite3.Connection) -> None:
    if not TEMPLATE_PATH.exists():
        return
    workbook = load_workbook(TEMPLATE_PATH, data_only=True)
    for sheet_name, category in SHEET_CATEGORIES.items():
        if sheet_name not in workbook.sheetnames:
            continue
        sheet = workbook[sheet_name]
        is_maternity = category == "Maternidad y Lactancia"
        for row in sheet.iter_rows(min_row=6, max_row=55, values_only=True):
            identifier = row[0] if row else None
            if identifier is None or str(identifier).strip() == "":
                continue
            identifier = str(identifier).strip()
            birth_date = as_date(row[1]) if is_maternity else None
            weight_columns = range(2, 7) if is_maternity else range(2, 6)
            animal_status = "Activo"
            event_date_index = 12 if is_maternity else 11
            event_type_index = 13 if is_maternity else 12
            notes_index = 14 if is_maternity else 13
            event_type = row[event_type_index] if len(row) > event_type_index else None
            if event_type and str(event_type).strip() in INACTIVE_EVENTS:
                animal_status = "Inactivo"
            db.execute(
                "INSERT OR IGNORE INTO animals "
                "(identifier, category, birth_date, status, notes) VALUES (?, ?, ?, ?, ?)",
                (identifier, category, birth_date, animal_status, ""),
            )
            animal_id = db.execute(
                "SELECT id FROM animals WHERE identifier = ?", (identifier,)
            ).fetchone()["id"]
            date_columns = range(2, 7) if is_maternity else range(2, 6)
            for weight_column, date_column in zip(weight_columns, date_columns):
                kg = row[weight_column] if len(row) > weight_column else None
                weighed_on = as_date(sheet.cell(4, date_column + 1).value)
                if isinstance(kg, (int, float)) and weighed_on:
                    db.execute(
                        "INSERT OR IGNORE INTO weights (animal_id, weighed_on, kg) "
                        "VALUES (?, ?, ?)",
                        (animal_id, weighed_on, float(kg)),
                    )
            if event_type:
                event_date = (
                    as_date(row[event_date_index])
                    if len(row) > event_date_index
                    else None
                )
                db.execute(
                    "INSERT INTO events (animal_id, event_date, event_type, notes) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        animal_id,
                        event_date or date.today().isoformat(),
                        str(event_type).strip(),
                        str(row[notes_index] or "") if len(row) > notes_index else "",
                    ),
                )

    foods_sheet = workbook["Alimentos"] if "Alimentos" in workbook.sheetnames else None
    if foods_sheet:
        for row in foods_sheet.iter_rows(min_row=6, max_row=15, values_only=True):
            name = row[0] if row else None
            if not name:
                continue
            db.execute(
                "INSERT OR IGNORE INTO foods "
                "(name, category, bags, kg_per_bag, consumption_per_animal_day, untracked_animals) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(name).strip(),
                    str(row[1] or "").strip(),
                    float(row[2] or 0),
                    float(row[3] or 0),
                    float(row[6] or 0),
                    max(
                        0,
                        int(row[5] or 0) - (
                            db.execute(
                                "SELECT COUNT(*) FROM animals WHERE category = ? AND status = 'Activo'",
                                (str(row[1] or "").strip(),),
                            ).fetchone()[0]
                            if row[1] else 0
                        ),
                    ),
                ),
            )


@app.on_event("startup")
def startup() -> None:
    initialize_database()


class AnimalCreate(BaseModel):
    identifier: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=80)
    birth_date: date | None = None
    notes: str = ""


class AnimalUpdate(BaseModel):
    identifier: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    birth_date: date | None = None
    notes: str | None = None
    status: str | None = Field(default=None, pattern="^(Activo|Inactivo)$")


class WeightCreate(BaseModel):
    weighed_on: date
    kg: float = Field(gt=0)


class EventCreate(BaseModel):
    event_date: date
    event_type: str = Field(min_length=1, max_length=80)
    notes: str = ""


class FoodCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = ""
    bags: float = Field(ge=0)
    kg_per_bag: float = Field(ge=0)
    consumption_per_animal_day: float = Field(ge=0)
    untracked_animals: int = Field(default=0, ge=0)


class FoodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = None
    bags: float | None = Field(default=None, ge=0)
    kg_per_bag: float | None = Field(default=None, ge=0)
    consumption_per_animal_day: float | None = Field(default=None, ge=0)
    untracked_animals: int | None = Field(default=None, ge=0)


def animal_details(db: sqlite3.Connection, animal: sqlite3.Row) -> dict[str, Any]:
    weights = db.execute(
        "SELECT weighed_on, kg FROM weights WHERE animal_id = ? ORDER BY weighed_on",
        (animal["id"],),
    ).fetchall()
    events = db.execute(
        "SELECT id, event_date, event_type, notes FROM events "
        "WHERE animal_id = ? ORDER BY event_date DESC, id DESC",
        (animal["id"],),
    ).fetchall()
    latest = weights[-1] if weights else None
    gdp = None
    if len(weights) >= 2:
        days = (date.fromisoformat(weights[-1]["weighed_on"]) -
                date.fromisoformat(weights[0]["weighed_on"])).days
        if days > 0:
            gdp = (weights[-1]["kg"] - weights[0]["kg"]) / days
    elif animal["category"] == "Maternidad y Lactancia" and latest and animal["birth_date"]:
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


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    objectives = {
        "Servicio-Gestación": 160,
        "Maternidad y Lactancia": 7,
        "Iniciación": 22,
        "Desarrollo": 65,
        "Terminación": 105,
    }
    with database() as db:
        animals = db.execute("SELECT * FROM animals").fetchall()
        active = [animal for animal in animals if animal["status"] == "Activo"]
        details = [animal_details(db, animal) for animal in active]
        weighted = [animal["latest_weight"] for animal in details if animal["latest_weight"] is not None]
        gains = [animal["average_daily_gain"] for animal in details if animal["average_daily_gain"] is not None]
        categories = []
        for category in [*SHEET_CATEGORIES.values(), "Otros animales"]:
            members = [animal for animal in active if animal["category"] == category]
            member_details = [animal_details(db, animal) for animal in members]
            weights = [animal["latest_weight"] for animal in member_details if animal["latest_weight"] is not None]
            category_gains = [
                animal["average_daily_gain"] for animal in member_details
                if animal["average_daily_gain"] is not None
            ]
            inactive = sum(
                1 for animal in animals
                if animal["category"] == category and animal["status"] == "Inactivo"
            )
            exits = db.execute(
                "SELECT COUNT(*) FROM events e JOIN animals a ON a.id = e.animal_id "
                "WHERE a.category = ? AND e.event_type IN ('Faena', 'Venta')",
                (category,),
            ).fetchone()[0]
            categories.append({
                "category": category,
                "active_animals": len(members),
                "average_weight": sum(weights) / len(weights) if weights else 0,
                "target_weight": objectives.get(category, 0),
                "average_daily_gain": sum(category_gains) / len(category_gains) if category_gains else 0,
                "max_weight": max(weights) if weights else 0,
                "deaths_or_losses": inactive,
                "exits": exits,
            })
        foods = [food_details(db, row) for row in db.execute("SELECT * FROM foods")]
        autonomies = [
            food["autonomy_days"] for food in foods
            if food["daily_consumption_kg"] > 0 and food["autonomy_days"] is not None
        ]
        return {
            "active_animals": len(active),
            "average_weight": sum(weighted) / len(weighted) if weighted else 0,
            "average_daily_gain": sum(gains) / len(gains) if gains else 0,
            "minimum_food_autonomy_days": min(autonomies) if autonomies else 0,
            "categories": categories,
            "food_alerts": [food for food in foods if food["stock_status"] in {"STOCK BAJO", "COMPRAR URGENTE"}],
        }


@app.get("/api/categories")
def get_categories() -> list[str]:
    return ANIMAL_CATEGORIES


@app.get("/api/food-categories")
def get_food_categories() -> list[str]:
    return CATEGORIES + ["Amamantando"]


@app.get("/api/animals")
def list_animals(
    category: str | None = None,
    status: str | None = None,
    search: str | None = Query(default=None, max_length=100),
) -> list[dict[str, Any]]:
    with database() as db:
        query = "SELECT * FROM animals WHERE 1=1"
        params: list[Any] = []
        if category:
            query += " AND category = ?"
            params.append(category)
        if status:
            query += " AND status = ?"
            params.append(status)
        if search:
            query += " AND (identifier LIKE ? OR notes LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])
        query += " ORDER BY category, identifier"
        return [animal_details(db, animal) for animal in db.execute(query, params)]


@app.post("/api/animals", status_code=201)
def create_animal(payload: AnimalCreate) -> dict[str, Any]:
    try:
        with database() as db:
            cursor = db.execute(
                "INSERT INTO animals (identifier, category, birth_date, notes) "
                "VALUES (?, ?, ?, ?)",
                (
                    payload.identifier.strip(),
                    payload.category.strip(),
                    payload.birth_date.isoformat() if payload.birth_date else None,
                    payload.notes.strip(),
                ),
            )
            return animal_details(
                db, db.execute("SELECT * FROM animals WHERE id = ?", (cursor.lastrowid,)).fetchone()
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ya existe un animal con esa identificación.") from exc


@app.patch("/api/animals/{animal_id}")
def update_animal(animal_id: int, payload: AnimalUpdate) -> dict[str, Any]:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="No hay cambios para guardar.")
    if "birth_date" in values:
        values["birth_date"] = values["birth_date"].isoformat() if values["birth_date"] else None
    for key in ("identifier", "category", "notes"):
        if key in values and isinstance(values[key], str):
            values[key] = values[key].strip()
    try:
        with database() as db:
            cursor = db.execute(
                f"UPDATE animals SET {', '.join(f'{key} = ?' for key in values)} WHERE id = ?",
                [*values.values(), animal_id],
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Animal no encontrado.")
            animal = db.execute("SELECT * FROM animals WHERE id = ?", (animal_id,)).fetchone()
            return animal_details(db, animal)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ya existe un animal con esa identificación.") from exc


@app.post("/api/animals/{animal_id}/weights", status_code=201)
def add_weight(animal_id: int, payload: WeightCreate) -> dict[str, Any]:
    with database() as db:
        if not db.execute("SELECT 1 FROM animals WHERE id = ?", (animal_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Animal no encontrado.")
        try:
            db.execute(
                "INSERT INTO weights (animal_id, weighed_on, kg) VALUES (?, ?, ?)",
                (animal_id, payload.weighed_on.isoformat(), payload.kg),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409, detail="Ya existe un pesaje de este animal en esa fecha."
            ) from exc
        return animal_details(
            db, db.execute("SELECT * FROM animals WHERE id = ?", (animal_id,)).fetchone()
        )


@app.post("/api/animals/{animal_id}/events", status_code=201)
def add_event(animal_id: int, payload: EventCreate) -> dict[str, Any]:
    event_type = payload.event_type.strip()
    with database() as db:
        if not db.execute("SELECT 1 FROM animals WHERE id = ?", (animal_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Animal no encontrado.")
        db.execute(
            "INSERT INTO events (animal_id, event_date, event_type, notes) VALUES (?, ?, ?, ?)",
            (animal_id, payload.event_date.isoformat(), event_type, payload.notes.strip()),
        )
        if event_type in INACTIVE_EVENTS:
            db.execute("UPDATE animals SET status = 'Inactivo' WHERE id = ?", (animal_id,))
        return animal_details(
            db, db.execute("SELECT * FROM animals WHERE id = ?", (animal_id,)).fetchone()
        )


def food_details(db: sqlite3.Connection, food: sqlite3.Row) -> dict[str, Any]:
    tracked_count = db.execute(
        "SELECT COUNT(*) FROM animals WHERE category = ? AND status = 'Activo'",
        (food["category"],),
    ).fetchone()[0] if food["category"] else 0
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


@app.get("/api/foods")
def list_foods() -> list[dict[str, Any]]:
    with database() as db:
        return [
            food_details(db, food)
            for food in db.execute("SELECT * FROM foods ORDER BY name")
        ]


@app.post("/api/foods", status_code=201)
def create_food(payload: FoodCreate) -> dict[str, Any]:
    try:
        with database() as db:
            cursor = db.execute(
                "INSERT INTO foods "
                "(name, category, bags, kg_per_bag, consumption_per_animal_day, untracked_animals) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    payload.name.strip(),
                    payload.category.strip(),
                    payload.bags,
                    payload.kg_per_bag,
                    payload.consumption_per_animal_day,
                    payload.untracked_animals,
                ),
            )
            return food_details(
                db, db.execute("SELECT * FROM foods WHERE id = ?", (cursor.lastrowid,)).fetchone()
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ya existe un alimento con ese nombre.") from exc


@app.patch("/api/foods/{food_id}")
def update_food(food_id: int, payload: FoodUpdate) -> dict[str, Any]:
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="No hay cambios para guardar.")
    for key in ("name", "category"):
        if key in values and isinstance(values[key], str):
            values[key] = values[key].strip()
    try:
        with database() as db:
            cursor = db.execute(
                f"UPDATE foods SET {', '.join(f'{key} = ?' for key in values)} WHERE id = ?",
                [*values.values(), food_id],
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Alimento no encontrado.")
            food = db.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
            return food_details(db, food)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Ya existe un alimento con ese nombre.") from exc


def write_animal_sheets(workbook, db: sqlite3.Connection) -> None:
    for sheet_name, category in SHEET_CATEGORIES.items():
        if sheet_name not in workbook.sheetnames:
            continue
        sheet = workbook[sheet_name]
        is_maternity = category == "Maternidad y Lactancia"
        animals = db.execute(
            "SELECT * FROM animals WHERE category = ? ORDER BY identifier", (category,)
        ).fetchall()
        capacity = 50
        if len(animals) > capacity:
            sheet.insert_rows(56, len(animals) - capacity)
        last_data_row = 55 + max(0, len(animals) - capacity)
        for row_number in range(6, last_data_row + 1):
            for col in range(1, sheet.max_column + 1):
                sheet.cell(row_number, col).value = None
        weight_slots = 5 if is_maternity else 4
        all_dates = [
            row["weighed_on"]
            for row in db.execute(
                "SELECT DISTINCT w.weighed_on FROM weights w JOIN animals a "
                "ON a.id = w.animal_id WHERE a.category = ? ORDER BY w.weighed_on",
                (category,),
            )
        ]
        selected_dates = all_dates[-weight_slots:]
        for slot in range(weight_slots):
            header_col = 3 + slot
            header = sheet.cell(4, header_col)
            header.value = date.fromisoformat(selected_dates[slot]) if slot < len(selected_dates) else None
            if header.value:
                header.number_format = "dd/mm/yyyy"

        for offset, animal in enumerate(animals):
            row_number = 6 + offset
            weights = db.execute(
                "SELECT weighed_on, kg FROM weights WHERE animal_id = ? ORDER BY weighed_on",
                (animal["id"],),
            ).fetchall()
            weights_by_date = {weight["weighed_on"]: weight["kg"] for weight in weights}
            initial = weights[0]["kg"] if weights else None
            current = weights[-1]["kg"] if weights else None
            elapsed = None
            gdp = None
            gain = None
            if len(weights) >= 2:
                elapsed = (
                    date.fromisoformat(weights[-1]["weighed_on"])
                    - date.fromisoformat(weights[0]["weighed_on"])
                ).days
                if elapsed > 0:
                    gain = current - initial
                    gdp = gain / elapsed
            latest_event = db.execute(
                "SELECT * FROM events WHERE animal_id = ? ORDER BY event_date DESC, id DESC LIMIT 1",
                (animal["id"],),
            ).fetchone()
            sheet.cell(row_number, 1, animal["identifier"])
            if is_maternity:
                sheet.cell(row_number, 2, date.fromisoformat(animal["birth_date"]) if animal["birth_date"] else None)
                sheet.cell(row_number, 2).number_format = "dd/mm/yyyy"
                first_weight_col = 3
                for slot, weighed_on in enumerate(selected_dates):
                    sheet.cell(row_number, first_weight_col + slot, weights_by_date.get(weighed_on))
                summary_col = 8
                sheet.cell(row_number, 10, gain)
                age = (
                    (date.fromisoformat(weights[-1]["weighed_on"]) - date.fromisoformat(animal["birth_date"])).days
                    if animal["birth_date"] and weights else None
                )
                sheet.cell(row_number, 11, age)
                maternity_gdp = (
                    (current - 1.4) / age
                    if age and age > 0 and current is not None
                    else gdp
                )
                sheet.cell(row_number, 12, maternity_gdp)
                event_date_col, event_type_col, notes_col, status_col = 13, 14, 15, 16
                sheet.cell(row_number, status_col, "En lactancia" if animal["status"] == "Activo" else animal["status"])
            else:
                first_weight_col = 3
                for slot, weighed_on in enumerate(selected_dates):
                    sheet.cell(row_number, first_weight_col + slot, weights_by_date.get(weighed_on))
                sheet.cell(row_number, 2, category)
                summary_col = 7
                sheet.cell(row_number, 9, gain)
                sheet.cell(row_number, 10, elapsed)
                sheet.cell(row_number, 11, gdp)
                event_date_col, event_type_col, notes_col = 12, 13, 14
            sheet.cell(row_number, summary_col, initial)
            sheet.cell(row_number, summary_col + 1, current)
            if latest_event:
                sheet.cell(row_number, event_date_col, date.fromisoformat(latest_event["event_date"]))
                sheet.cell(row_number, event_date_col).number_format = "dd/mm/yyyy"
                sheet.cell(row_number, event_type_col, latest_event["event_type"])
                sheet.cell(row_number, notes_col, latest_event["notes"])

        summary_row = 56 + max(0, len(animals) - capacity)
        sheet.cell(summary_row, 1, "RESUMEN / PROMEDIO")
        sheet.cell(summary_row, 2, f"{len(animals)} cab.")
        avg_weight = (
            sum(
                (db.execute("SELECT kg FROM weights WHERE animal_id = ? ORDER BY weighed_on DESC LIMIT 1", (animal["id"],)).fetchone() or {"kg": 0})["kg"]
                for animal in animals
            ) / len(animals)
            if animals else 0
        )
        sheet.cell(summary_row, 9 if is_maternity else 8, avg_weight)


def write_other_animals_sheet(workbook, db: sqlite3.Connection) -> None:
    animals = db.execute(
        "SELECT * FROM animals WHERE category = 'Otros animales' ORDER BY identifier"
    ).fetchall()
    if not animals and "Otros animales" not in workbook.sheetnames:
        return
    sheet = workbook["Otros animales"] if "Otros animales" in workbook.sheetnames else workbook.create_sheet("Otros animales")
    sheet.cell(1, 1, "GRANJA OBERLIN | OTROS ANIMALES")
    sheet.cell(2, 1, "Identificación, categoría, pesajes y trazabilidad de eventos.")
    headers = [
        "Identificación", "Categoría", "Pesaje 1 (kg)", "Pesaje 2 (kg)",
        "Pesaje 3 (kg)", "Pesaje 4 (kg)", "Peso Inicial (kg)",
        "Peso Actual (kg)", "Ganancia Total (kg)", "Días en Control",
        "GDP (kg/día)", "Fecha del Evento", "Evento", "Observaciones", "Estado",
    ]
    for column, header in enumerate(headers, start=1):
        sheet.cell(4, column, header)
    for row_number in range(6, max(sheet.max_row, len(animals) + 5) + 1):
        for column in range(1, 16):
            sheet.cell(row_number, column).value = None
    dates = [
        row["weighed_on"] for row in db.execute(
            "SELECT DISTINCT w.weighed_on FROM weights w JOIN animals a "
            "ON a.id = w.animal_id WHERE a.category = 'Otros animales' ORDER BY w.weighed_on"
        )
    ][-4:]
    for slot, weighed_on in enumerate(dates, start=3):
        sheet.cell(4, slot, date.fromisoformat(weighed_on))
        sheet.cell(4, slot).number_format = "dd/mm/yyyy"
    for offset, animal in enumerate(animals):
        row_number = 6 + offset
        weights = db.execute(
            "SELECT weighed_on, kg FROM weights WHERE animal_id = ? ORDER BY weighed_on",
            (animal["id"],),
        ).fetchall()
        weight_by_date = {row["weighed_on"]: row["kg"] for row in weights}
        initial = weights[0]["kg"] if weights else None
        current = weights[-1]["kg"] if weights else None
        elapsed = (
            (date.fromisoformat(weights[-1]["weighed_on"]) -
             date.fromisoformat(weights[0]["weighed_on"])).days
            if len(weights) > 1 else None
        )
        gain = current - initial if current is not None and initial is not None else None
        event = db.execute(
            "SELECT * FROM events WHERE animal_id = ? ORDER BY event_date DESC, id DESC LIMIT 1",
            (animal["id"],),
        ).fetchone()
        values = [animal["identifier"], animal["category"]]
        values.extend([weight_by_date.get(day) for day in dates] + [None] * (4 - len(dates)))
        values.extend([initial, current, gain, elapsed, gain / elapsed if elapsed else None])
        values.extend([
            date.fromisoformat(event["event_date"]) if event else None,
            event["event_type"] if event else None,
            event["notes"] if event else None,
            animal["status"],
        ])
        for column, value in enumerate(values, start=1):
            sheet.cell(row_number, column, value)


def write_food_sheet(workbook, db: sqlite3.Connection) -> list[dict[str, Any]]:
    if "Alimentos" not in workbook.sheetnames:
        return []
    sheet = workbook["Alimentos"]
    foods = [food_details(db, row) for row in db.execute("SELECT * FROM foods ORDER BY id")]
    extra_rows = max(0, len(foods) - 10)
    if extra_rows:
        sheet.insert_rows(16, extra_rows)
    for row_number in range(6, 16 + extra_rows):
        for col in range(1, 13):
            sheet.cell(row_number, col).value = None
    for index, food in enumerate(foods, start=6):
        values = [
            food["name"], food["category"], food["bags"], food["kg_per_bag"],
            food["total_stock_kg"], food["active_animals"],
            food["consumption_per_animal_day"], food["daily_consumption_kg"],
            food["autonomy_days"] or 0, food["estimated_depletion"] or "Sin consumo",
            food["stock_status"],
        ]
        for col, value in enumerate(values, start=1):
            sheet.cell(index, col, value)
    total_row = 16 + extra_rows
    sheet.cell(total_row, 1, "TOTAL INVENTARIO ALIMENTOS")
    sheet.cell(total_row, 3, sum(food["bags"] for food in foods))
    sheet.cell(total_row, 6, sum(food["total_stock_kg"] for food in foods))
    sheet.cell(total_row, 9, sum(food["daily_consumption_kg"] for food in foods))
    return foods


def update_totals_sheet(workbook, db: sqlite3.Connection) -> None:
    if "Totales" not in workbook.sheetnames:
        return
    sheet = workbook["Totales"]
    categories = {
        "Servicio - Gestación": "Servicio-Gestación",
        "Maternidad y Lactancia": "Maternidad y Lactancia",
        "Iniciación": "Iniciación",
        "Desarrollo": "Desarrollo",
        "Terminación": "Terminación",
    }
    for row in range(6, sheet.max_row + 1):
        label = sheet.cell(row, 1).value
        if label in categories:
            count = db.execute(
                "SELECT COUNT(*) FROM animals WHERE category = ? AND status = 'Activo'",
                (categories[label],),
            ).fetchone()[0]
            sheet.cell(row, 3, count)
    other_count = db.execute(
        "SELECT COUNT(*) FROM animals WHERE category = 'Otros animales' AND status = 'Activo'"
    ).fetchone()[0]
    if other_count:
        sheet.cell(11, 1, "Otros animales")
        sheet.cell(11, 3, other_count)


def write_conversion_sheet(workbook, db: sqlite3.Connection) -> None:
    if "Conversion y Mortalidad" not in workbook.sheetnames:
        return
    sheet = workbook["Conversion y Mortalidad"]
    categories = ["Iniciación", "Desarrollo", "Terminación"]
    targets = {"Iniciación": 1.7, "Desarrollo": 2.5, "Terminación": 3.0}
    totals = {"animals": 0, "days": 0, "feed": 0, "gain": 0}
    for row_number, category in enumerate(categories, start=6):
        animals = db.execute(
            "SELECT * FROM animals WHERE category = ? AND status = 'Activo'", (category,)
        ).fetchall()
        measured = []
        for animal in animals:
            weights = db.execute(
                "SELECT weighed_on, kg FROM weights WHERE animal_id = ? ORDER BY weighed_on",
                (animal["id"],),
            ).fetchall()
            if len(weights) > 1:
                days = (
                    date.fromisoformat(weights[-1]["weighed_on"])
                    - date.fromisoformat(weights[0]["weighed_on"])
                ).days
                if days > 0:
                    measured.append((days, weights[-1]["kg"] - weights[0]["kg"]))
        animal_days = sum(days for days, _ in measured)
        kg_gained = sum(gain for _, gain in measured)
        daily_feed = sum(
            food["consumption_per_animal_day"]
            for food in db.execute(
                "SELECT consumption_per_animal_day FROM foods WHERE category = ?",
                (category,),
            )
        )
        feed_consumed = animal_days * daily_feed
        ica = feed_consumed / kg_gained if kg_gained > 0 else 0
        evaluation = (
            "SIN DATOS" if kg_gained <= 0 else
            "REVISAR CONSUMO" if ica > targets[category] else "OK"
        )
        values = [
            category, len(measured), animal_days, daily_feed, feed_consumed,
            kg_gained, ica, targets[category], evaluation,
        ]
        for column, value in enumerate(values, start=1):
            sheet.cell(row_number, column, value)
        totals["animals"] += len(measured)
        totals["days"] += animal_days
        totals["feed"] += feed_consumed
        totals["gain"] += kg_gained
    total_values = [
        "TOTAL / PROMEDIO GENERAL",
        totals["animals"],
        totals["days"],
        totals["feed"] / totals["days"] if totals["days"] else 0,
        totals["feed"],
        totals["gain"],
        totals["feed"] / totals["gain"] if totals["gain"] > 0 else 0,
        2.4,
        "",
    ]
    for column, value in enumerate(total_values, start=1):
        sheet.cell(9, column, value)

    birth_summary: dict[str, list[float]] = {}
    maternity_animals = db.execute(
        "SELECT * FROM animals WHERE category = 'Maternidad y Lactancia' AND birth_date IS NOT NULL"
    ).fetchall()
    for animal in maternity_animals:
        entry = birth_summary.setdefault(animal["birth_date"], [0, 0, 0])
        entry[0] += 1
        latest = db.execute(
            "SELECT kg FROM weights WHERE animal_id = ? ORDER BY weighed_on DESC LIMIT 1",
            (animal["id"],),
        ).fetchone()
        if latest:
            entry[1] += latest["kg"]
            entry[2] += 1
    birth_dates = sorted(birth_summary)[-4:]
    for row_number in range(14, 18):
        for column in range(1, 4):
            sheet.cell(row_number, column).value = None
    for offset, birth_date in enumerate(birth_dates):
        row_number = 14 + offset
        count, total_weight, weighed_count = birth_summary[birth_date]
        sheet.cell(row_number, 1, date.fromisoformat(birth_date))
        sheet.cell(row_number, 2, count)
        sheet.cell(row_number, 3, total_weight / weighed_count if weighed_count else 0)
    sheet.cell(18, 1, "TOTAL NACIMIENTOS")
    sheet.cell(18, 2, sum(count for count, _, _ in birth_summary.values()))
    weighted_count = sum(count for _, _, count in birth_summary.values())
    sheet.cell(
        18, 3,
        sum(weight for _, weight, _ in birth_summary.values()) / weighted_count
        if weighted_count else 0,
    )

    mortality_categories = [
        "Servicio-Gestación", "Maternidad y Lactancia", "Iniciación",
        "Desarrollo", "Terminación", "Otros animales",
    ]
    for offset, category in enumerate(mortality_categories):
        row_number = 14 + offset
        entered = db.execute(
            "SELECT COUNT(*) FROM animals WHERE category = ?", (category,)
        ).fetchone()[0]
        losses = db.execute(
            "SELECT COUNT(DISTINCT a.id) FROM animals a JOIN events e ON e.animal_id = a.id "
            "WHERE a.category = ? AND e.event_type IN ('Muerto', 'Muerte', 'Baja')",
            (category,),
        ).fetchone()[0]
        sheet.cell(row_number, 5, category)
        sheet.cell(row_number, 6, entered)
        sheet.cell(row_number, 7, losses)
        sheet.cell(row_number, 8, losses / entered * 100 if entered else 0)
    entered_total = db.execute("SELECT COUNT(*) FROM animals").fetchone()[0]
    loss_total = db.execute(
        "SELECT COUNT(DISTINCT a.id) FROM animals a JOIN events e ON e.animal_id = a.id "
        "WHERE e.event_type IN ('Muerto', 'Muerte', 'Baja')"
    ).fetchone()[0]
    sheet.cell(20, 5, "TOTAL ESTABLECIMIENTO")
    sheet.cell(20, 6, entered_total)
    sheet.cell(20, 7, loss_total)
    sheet.cell(20, 8, loss_total / entered_total * 100 if entered_total else 0)


def preserve_template_extensions(template_path: Path, workbook_bytes: bytes) -> bytes:
    output = BytesIO()
    with ZipFile(template_path) as template, ZipFile(BytesIO(workbook_bytes)) as exported:
        with ZipFile(output, "w", ZIP_DEFLATED) as result:
            for item in exported.infolist():
                contents = exported.read(item.filename)
                if item.filename.startswith("xl/worksheets/") and item.filename.endswith(".xml"):
                    try:
                        original = template.read(item.filename)
                    except KeyError:
                        original = b""
                    original_extension = re.search(
                        rb"<extLst(?:\s[^>]*)?>.*?</extLst>", original, re.DOTALL
                    )
                    if original_extension:
                        current_extension = re.search(
                            rb"<extLst(?:\s[^>]*)?>.*?</extLst>", contents, re.DOTALL
                        )
                        if current_extension:
                            contents = (
                                contents[:current_extension.start()]
                                + original_extension.group(0)
                                + contents[current_extension.end():]
                            )
                        else:
                            source_root = re.search(rb"<worksheet\b([^>]*)>", original)
                            result_root = re.search(rb"<worksheet\b([^>]*)>", contents)
                            if source_root and result_root:
                                source_namespaces = re.findall(
                                    rb"xmlns:[\w.-]+=\"[^\"]+\"", source_root.group(1)
                                )
                                result_root_attributes = result_root.group(1)
                                additions = [
                                    namespace for namespace in source_namespaces
                                    if namespace.split(b"=", 1)[0] not in result_root_attributes
                                ]
                                if additions:
                                    root = result_root.group(0)[:-1] + b" " + b" ".join(additions) + b">"
                                    contents = (
                                        contents[:result_root.start()]
                                        + root
                                        + contents[result_root.end():]
                                    )
                            closing_tag = b"</worksheet>"
                            closing_index = contents.rfind(closing_tag)
                            if closing_index >= 0:
                                contents = (
                                    contents[:closing_index]
                                    + original_extension.group(0)
                                    + contents[closing_index:]
                                )
                result.writestr(item, contents)
    return output.getvalue()


def update_dashboard(workbook, db: sqlite3.Connection, foods: list[dict[str, Any]]) -> None:
    if "Dashboard" not in workbook.sheetnames:
        return
    sheet = workbook["Dashboard"]
    sheet.insert_rows(14, 1)
    active_count = db.execute(
        "SELECT COUNT(*) FROM animals WHERE status = 'Activo'"
    ).fetchone()[0]
    current_weights = db.execute(
        "SELECT w.kg FROM weights w JOIN animals a ON a.id = w.animal_id "
        "WHERE a.status = 'Activo' AND w.weighed_on = "
        "(SELECT MAX(w2.weighed_on) FROM weights w2 WHERE w2.animal_id = a.id)"
    ).fetchall()
    avg_weight = sum(row["kg"] for row in current_weights) / len(current_weights) if current_weights else 0
    gains = [
        animal_details(db, animal)["average_daily_gain"]
        for animal in db.execute("SELECT * FROM animals WHERE status = 'Activo'")
    ]
    valid_gains = [gain for gain in gains if gain is not None]
    avg_gdp = sum(valid_gains) / len(valid_gains) if valid_gains else 0
    autonomies = [
        food["autonomy_days"] for food in foods
        if food["daily_consumption_kg"] > 0 and food["autonomy_days"] is not None
    ]
    sheet.cell(5, 1, active_count)
    sheet.cell(5, 3, avg_weight)
    sheet.cell(5, 5, avg_gdp)
    sheet.cell(5, 7, min(autonomies) if autonomies else 0)
    objectives = {
        "Servicio-Gestación": 160,
        "Maternidad y Lactancia": 7,
        "Iniciación": 22,
        "Desarrollo": 65,
        "Terminación": 105,
    }
    for index, category in enumerate(SHEET_CATEGORIES.values(), start=9):
        animals = db.execute(
            "SELECT * FROM animals WHERE category = ? AND status = 'Activo'", (category,)
        ).fetchall()
        latest_weights = [
            animal_details(db, animal)["latest_weight"] for animal in animals
        ]
        latest_weights = [weight for weight in latest_weights if weight is not None]
        category_gains = [
            animal_details(db, animal)["average_daily_gain"] for animal in animals
        ]
        category_gains = [gain for gain in category_gains if gain is not None]
        deaths = db.execute(
            "SELECT COUNT(DISTINCT a.id) FROM events e JOIN animals a ON a.id = e.animal_id "
            "WHERE a.category = ? AND e.event_type IN ('Muerto', 'Muerte', 'Baja', 'Abigeato')",
            (category,),
        ).fetchone()[0]
        exits = db.execute(
            "SELECT COUNT(*) FROM events e JOIN animals a ON a.id = e.animal_id "
            "WHERE a.category = ? AND e.event_type IN ('Faena', 'Venta')", (category,)
        ).fetchone()[0]
        sheet.cell(index, 1, category)
        sheet.cell(index, 2, len(animals))
        sheet.cell(index, 3, sum(latest_weights) / len(latest_weights) if latest_weights else 0)
        sheet.cell(index, 4, objectives[category])
        sheet.cell(index, 5, sum(category_gains) / len(category_gains) if category_gains else 0)
        sheet.cell(index, 6, max(latest_weights) if latest_weights else 0)
        sheet.cell(index, 7, deaths)
        sheet.cell(index, 8, exits)
    other_animals = db.execute(
        "SELECT * FROM animals WHERE category = 'Otros animales' AND status = 'Activo'"
    ).fetchall()
    other_weights = [
        animal_details(db, animal)["latest_weight"] for animal in other_animals
    ]
    other_weights = [weight for weight in other_weights if weight is not None]
    other_gains = [
        animal_details(db, animal)["average_daily_gain"] for animal in other_animals
    ]
    other_gains = [gain for gain in other_gains if gain is not None]
    sheet.cell(14, 1, "Otros animales")
    sheet.cell(14, 2, len(other_animals))
    sheet.cell(14, 3, sum(other_weights) / len(other_weights) if other_weights else 0)
    sheet.cell(14, 4, 0)
    sheet.cell(14, 5, sum(other_gains) / len(other_gains) if other_gains else 0)
    sheet.cell(14, 6, max(other_weights) if other_weights else 0)
    total_row = 15
    sheet.cell(total_row, 2, active_count)
    sheet.cell(total_row, 3, avg_weight)
    sheet.cell(total_row, 5, avg_gdp)
    sheet.cell(total_row, 6, max((row["kg"] for row in current_weights), default=0))
    sheet.cell(total_row, 7, db.execute(
        "SELECT COUNT(DISTINCT a.id) FROM events e JOIN animals a ON a.id = e.animal_id "
        "WHERE e.event_type IN ('Muerto', 'Muerte', 'Baja', 'Abigeato')"
    ).fetchone()[0])
    sheet.cell(total_row, 8, db.execute(
        "SELECT COUNT(*) FROM events WHERE event_type IN ('Faena', 'Venta')"
    ).fetchone()[0])


@app.get("/api/export.xlsx")
def export_workbook() -> StreamingResponse:
    if not TEMPLATE_PATH.exists():
        raise HTTPException(status_code=500, detail="No se encontró la plantilla Excel.")
    try:
        with database() as db:
            workbook = load_workbook(TEMPLATE_PATH)
            write_animal_sheets(workbook, db)
            write_other_animals_sheet(workbook, db)
            foods = write_food_sheet(workbook, db)
            update_dashboard(workbook, db, foods)
            update_totals_sheet(workbook, db)
            write_conversion_sheet(workbook, db)
            output = BytesIO()
            workbook.save(output)
            output = BytesIO(preserve_template_extensions(TEMPLATE_PATH, output.getvalue()))
            output.seek(0)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"No se pudo generar el Excel: {exc}") from exc
    filename = f"Granja_Oberlin_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
