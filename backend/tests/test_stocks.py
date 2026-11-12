import uuid

from backend.tests.test_stockwise import client


def test_stocks_list():
    response = client.get('/api/stocks')
    assert response.status_code == 200


def test_stock_movement_history_includes_entries_and_exits():
    ingredient_name = f"Movement-{uuid.uuid4().hex}"
    ingredient_response = client.post(
        "/api/ingredients",
        json={
            "name": ingredient_name,
            "unit_of_measure": "kg",
            "min_threshold": 0,
        },
    )
    assert ingredient_response.status_code == 200, ingredient_response.text
    ingredient_id = ingredient_response.json()["id"]

    entry_response = client.post(
        "/api/stocks/entrees",
        json={"ingredient_id": ingredient_id, "quantity": 10},
    )
    assert entry_response.status_code == 200, entry_response.text
    exit_response = client.post(
        "/api/stocks/sorties",
        json={"ingredient_id": ingredient_id, "quantity": 3},
    )
    assert exit_response.status_code == 200, exit_response.text

    history_response = client.get("/api/stocks/mouvements")

    assert history_response.status_code == 200, history_response.text
    movements = [
        movement
        for movement in history_response.json()
        if movement["ingredient_id"] == ingredient_id
    ]
    assert len(movements) == 2
    assert {
        (
            movement["ingredient"]["name"],
            movement["movement_type"],
            movement["quantity"],
        )
        for movement in movements
    } == {
        (ingredient_name, "entry", 10.0),
        (ingredient_name, "exit", 3.0),
    }
    assert all(movement["movement_date"] for movement in movements)
