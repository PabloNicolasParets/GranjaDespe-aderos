from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any

from openpyxl import load_workbook

from config import DB_PATH, INACTIVE_EVENTS, SHEET_CATEGORIES, TEMPLATE_PATH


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
            CREATE TABLE IF NOT EXISTS rag_documents (
                id INTEGER PRIMARY KEY,
                filename TEXT NOT NULL,
                content_type TEXT NOT NULL DEFAULT 'text/plain',
                content_hash TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rag_chunks (
                id INTEGER PRIMARY KEY,
                document_id INTEGER NOT NULL REFERENCES rag_documents(id) ON DELETE CASCADE,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT,
                UNIQUE(document_id, chunk_index)
            );
            CREATE INDEX IF NOT EXISTS idx_rag_chunks_document ON rag_chunks(document_id);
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
        food_columns = {row["name"] for row in db.execute("PRAGMA table_info(foods)")}
        if "untracked_animals" not in food_columns:
            db.execute(
                "ALTER TABLE foods ADD COLUMN untracked_animals INTEGER NOT NULL DEFAULT 0"
            )
        if db.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 0:
            seed_from_workbook(db)


class AnimalRepository:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def list(
        self,
        category: str | None = None,
        status: str | None = None,
        search: str | None = None,
    ) -> list[sqlite3.Row]:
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
        return self.db.execute(query, params).fetchall()

    def get(self, animal_id: int) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM animals WHERE id = ?", (animal_id,)
        ).fetchone()

    def create(
        self, identifier: str, category: str, birth_date: str | None, notes: str
    ) -> int:
        cursor = self.db.execute(
            "INSERT INTO animals (identifier, category, birth_date, notes) "
            "VALUES (?, ?, ?, ?)",
            (identifier, category, birth_date, notes),
        )
        return cursor.lastrowid

    def update(self, animal_id: int, values: dict[str, Any]) -> int:
        assignments = ", ".join(f"{key} = ?" for key in values)
        cursor = self.db.execute(
            f"UPDATE animals SET {assignments} WHERE id = ?",
            [*values.values(), animal_id],
        )
        return cursor.rowcount

    def weights(self, animal_id: int) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT weighed_on, kg FROM weights WHERE animal_id = ? ORDER BY weighed_on",
            (animal_id,),
        ).fetchall()

    def events(self, animal_id: int) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT id, event_date, event_type, notes FROM events "
            "WHERE animal_id = ? ORDER BY event_date DESC, id DESC",
            (animal_id,),
        ).fetchall()

    def add_weight(self, animal_id: int, weighed_on: str, kg: float) -> None:
        self.db.execute(
            "INSERT INTO weights (animal_id, weighed_on, kg) VALUES (?, ?, ?)",
            (animal_id, weighed_on, kg),
        )

    def add_event(
        self, animal_id: int, event_date: str, event_type: str, notes: str
    ) -> None:
        self.db.execute(
            "INSERT INTO events (animal_id, event_date, event_type, notes) "
            "VALUES (?, ?, ?, ?)",
            (animal_id, event_date, event_type, notes),
        )
        if event_type in INACTIVE_EVENTS:
            self.db.execute(
                "UPDATE animals SET status = 'Inactivo' WHERE id = ?", (animal_id,)
            )

    def count_events(self, category: str, event_types: tuple[str, ...]) -> int:
        placeholders = ", ".join("?" for _ in event_types)
        return self.db.execute(
            "SELECT COUNT(*) FROM events e JOIN animals a ON a.id = e.animal_id "
            f"WHERE a.category = ? AND e.event_type IN ({placeholders})",
            (category, *event_types),
        ).fetchone()[0]


class FoodRepository:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def list(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM foods ORDER BY name").fetchall()

    def list_for_dashboard(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM foods").fetchall()

    def get(self, food_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()

    def active_animal_count(self, category: str) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM animals WHERE category = ? AND status = 'Activo'",
            (category,),
        ).fetchone()[0]

    def create(self, values: dict[str, Any]) -> int:
        cursor = self.db.execute(
            "INSERT INTO foods "
            "(name, category, bags, kg_per_bag, consumption_per_animal_day, untracked_animals) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                values["name"],
                values["category"],
                values["bags"],
                values["kg_per_bag"],
                values["consumption_per_animal_day"],
                values["untracked_animals"],
            ),
        )
        return cursor.lastrowid

    def update(self, food_id: int, values: dict[str, Any]) -> int:
        assignments = ", ".join(f"{key} = ?" for key in values)
        cursor = self.db.execute(
            f"UPDATE foods SET {assignments} WHERE id = ?",
            [*values.values(), food_id],
        )
        return cursor.rowcount
