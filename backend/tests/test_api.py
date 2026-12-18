from datetime import date, timedelta

import pytest


def test_animal_api_crud_weights_and_events(client):
    response = client.post(
        "/api/animals",
        json={
            "identifier": "CERDO-001",
            "category": "Iniciación",
            "notes": " ingreso ",
        },
    )
    assert response.status_code == 201
    animal = response.json()
    animal_id = animal["id"]
    assert animal["identifier"] == "CERDO-001"
    assert animal["notes"] == "ingreso"
    assert animal["average_daily_gain"] is None

    assert client.post(
        "/api/animals",
        json={"identifier": "CERDO-001", "category": "Iniciación"},
    ).status_code == 409

    first_date = date(2026, 1, 1)
    response = client.post(
        f"/api/animals/{animal_id}/weights",
        json={"weighed_on": first_date.isoformat(), "kg": 20},
    )
    assert response.status_code == 201
    assert response.json()["average_daily_gain"] is None

    response = client.post(
        f"/api/animals/{animal_id}/weights",
        json={
            "weighed_on": (first_date + timedelta(days=10)).isoformat(),
            "kg": 25,
        },
    )
    assert response.status_code == 201
    assert response.json()["latest_weight"] == 25
    assert response.json()["average_daily_gain"] == 0.5

    assert client.post(
        f"/api/animals/{animal_id}/weights",
        json={"weighed_on": (first_date + timedelta(days=10)).isoformat(), "kg": 26},
    ).status_code == 409

    response = client.patch(
        f"/api/animals/{animal_id}",
        json={"notes": " actualizado ", "status": "Inactivo"},
    )
    assert response.status_code == 200
    assert response.json()["notes"] == "actualizado"
    assert response.json()["status"] == "Inactivo"

    response = client.post(
        f"/api/animals/{animal_id}/events",
        json={
            "event_date": date.today().isoformat(),
            "event_type": "Faena",
            "notes": "salida",
        },
    )
    assert response.status_code == 201
    assert response.json()["status"] == "Inactivo"
    assert response.json()["events"][0]["event_type"] == "Faena"

    response = client.get("/api/animals", params={"search": "CERDO-001"})
    assert response.status_code == 200
    assert [animal["id"] for animal in response.json()] == [animal_id]


def test_animal_api_reports_missing_resources_and_invalid_payloads(client):
    assert client.patch("/api/animals/999", json={"notes": "x"}).status_code == 404
    assert client.post(
        "/api/animals/999/weights",
        json={"weighed_on": date.today().isoformat(), "kg": 10},
    ).status_code == 404
    assert client.post(
        "/api/animals",
        json={"identifier": "", "category": "Iniciación"},
    ).status_code == 422


def test_maternity_animal_gdp_uses_birth_weight_baseline(client):
    birth_date = date(2026, 1, 1)
    response = client.post(
        "/api/animals",
        json={
            "identifier": "LECHON-001",
            "category": "Maternidad y Lactancia",
            "birth_date": birth_date.isoformat(),
        },
    )
    assert response.status_code == 201
    animal_id = response.json()["id"]

    response = client.post(
        f"/api/animals/{animal_id}/weights",
        json={
            "weighed_on": (birth_date + timedelta(days=10)).isoformat(),
            "kg": 8,
        },
    )
    assert response.status_code == 201
    assert response.json()["average_daily_gain"] == pytest.approx(0.66)


def test_food_inventory_autonomy_and_stock_alerts(client):
    for identifier in ("CERDO-101", "CERDO-102"):
        response = client.post(
            "/api/animals",
            json={"identifier": identifier, "category": "Iniciación"},
        )
        assert response.status_code == 201

    response = client.post(
        "/api/foods",
        json={
            "name": "Balanceado",
            "category": "Iniciación",
            "bags": 4,
            "kg_per_bag": 25,
            "consumption_per_animal_day": 0.5,
            "untracked_animals": 1,
        },
    )
    assert response.status_code == 201
    food = response.json()
    food_id = food["id"]
    assert food["active_animals"] == 3
    assert food["total_stock_kg"] == 100
    assert food["daily_consumption_kg"] == 1.5
    assert food["autonomy_days"] == 100 / 1.5
    assert food["estimated_depletion"] == (
        date.today() + timedelta(days=66)
    ).isoformat()
    assert food["stock_status"] == "OK"

    response = client.patch(f"/api/foods/{food_id}", json={"bags": 0.54})
    assert response.status_code == 200
    assert response.json()["autonomy_days"] == 9
    assert response.json()["stock_status"] == "STOCK BAJO"

    response = client.patch(f"/api/foods/{food_id}", json={"bags": 0.135})
    assert response.status_code == 200
    food = response.json()
    assert food["total_stock_kg"] == 3.375
    assert food["autonomy_days"] == 2.25
    assert food["stock_status"] == "COMPRAR URGENTE"

    response = client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.json()["minimum_food_autonomy_days"] == 2.25
    assert [item["id"] for item in response.json()["food_alerts"]] == [food_id]


def test_food_without_consumption_and_duplicate_name(client):
    payload = {
        "name": "Sin consumo",
        "category": "",
        "bags": 2,
        "kg_per_bag": 25,
        "consumption_per_animal_day": 0,
    }
    response = client.post("/api/foods", json=payload)
    assert response.status_code == 201
    assert response.json()["autonomy_days"] is None
    assert response.json()["estimated_depletion"] is None
    assert response.json()["stock_status"] == "SIN CONSUMO"

    assert client.post("/api/foods", json=payload).status_code == 409
    assert client.patch("/api/foods/999", json={"bags": 1}).status_code == 404
