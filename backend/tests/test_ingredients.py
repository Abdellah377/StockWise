import uuid

from backend.tests.test_stockwise import client


def test_ingredients_list():
    response = client.get('/api/ingredients')
    assert response.status_code == 200


def test_search_ingredients_returns_matching_poulet():
    ingredient = _create_ingredient("Poulet-search")

    response = client.get("/api/ingredients/search", params={"name": "Poulet"})

    assert response.status_code == 200, response.text
    assert any(item["id"] == ingredient["id"] for item in response.json())


def test_search_ingredients_with_no_match_returns_empty_list():
    response = client.get(
        "/api/ingredients/search",
        params={"name": f"missing-{uuid.uuid4().hex}"},
    )

    assert response.status_code == 200
    assert response.json() == []


def _create_ingredient(name):
    unique_name = f"{name}-{uuid.uuid4().hex}"
    response = client.post(
        "/api/ingredients",
        json={
            "name": unique_name,
            "category": "viande",
            "unit_of_measure": "g",
            "min_threshold": 1000,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_update_ingredient_minimum_threshold():
    ingredient = _create_ingredient("Poulet-threshold")

    response = client.put(
        f"/api/ingredients/{ingredient['id']}",
        json={"min_threshold": 3000},
    )

    assert response.status_code == 200, response.text
    assert response.json()["min_threshold"] == 3000
    assert client.get(f"/api/ingredients/{ingredient['id']}").json()["min_threshold"] == 3000


def test_update_ingredient_with_same_name_is_allowed():
    ingredient = _create_ingredient("Poulet-same-name")

    response = client.put(
        f"/api/ingredients/{ingredient['id']}",
        json={"name": ingredient["name"], "min_threshold": 3000},
    )

    assert response.status_code == 200, response.text
    assert response.json()["id"] == ingredient["id"]
    assert response.json()["name"] == ingredient["name"]
    assert response.json()["min_threshold"] == 3000


def test_update_ingredient_with_another_ingredients_name_returns_conflict():
    target = _create_ingredient("Poulet-target")
    other = _create_ingredient("Poulet-existing")

    response = client.put(
        f"/api/ingredients/{target['id']}",
        json={"name": other["name"]},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Ingredient with same name already exists"


def test_update_nonexistent_ingredient_returns_not_found():
    response = client.put(
        "/api/ingredients/2147483647",
        json={"min_threshold": 3000},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ingredient not found"
