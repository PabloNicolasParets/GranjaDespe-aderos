from repositories import database
from services import ai_tools


def test_copilot_tools_read_real_farm_data(client):
    animal = client.post(
        "/api/animals",
        json={"identifier": "MM-001", "category": "Iniciación", "notes": "Lote de prueba"},
    )
    assert animal.status_code == 201
    food = client.post(
        "/api/foods",
        json={
            "name": "Alimento iniciador",
            "category": "Iniciación",
            "bags": 4,
            "kg_per_bag": 25,
            "consumption_per_animal_day": 0.5,
            "untracked_animals": 0,
        },
    )
    assert food.status_code == 201

    with database() as db:
        overview = ai_tools.execute_tool(db, "get_farm_overview")
        inventory = ai_tools.execute_tool(db, "get_food_inventory")
        autonomy = ai_tools.execute_tool(db, "get_food_autonomy")
        details = ai_tools.execute_tool(db, "get_animal_details", {"identifier": "MM-001"})
        history = ai_tools.execute_tool(db, "get_weight_history", {"identifier": "MM-001"})
        events = ai_tools.execute_tool(db, "get_production_events", {"limit": 5})
        gdp = ai_tools.execute_tool(db, "calculate_category_gdp")

    assert overview["active_animals"] == 1
    assert inventory["foods"][0]["name"] == "Alimento iniciador"
    assert autonomy["foods"][0]["autonomy_days"] == 200
    assert details["found"] is True
    assert details["animal"]["identifier"] == "MM-001"
    assert history["weights"] == []
    assert events["events"] == []
    assert any(row["category"] == "Iniciación" for row in gdp["categories"])


def test_copilot_tools_reject_unknown_tool_and_missing_arguments(client):
    with database() as db:
        try:
            ai_tools.execute_tool(db, "delete_all_animals")
            assert False, "Unknown tool should be rejected"
        except ValueError as exc:
            assert "no permitida" in str(exc)

        try:
            ai_tools.execute_tool(db, "get_animal_details", {})
            assert False, "Missing identifier should be rejected"
        except ValueError as exc:
            assert "identifier" in str(exc)
