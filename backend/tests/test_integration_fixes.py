import uuid
from datetime import datetime, timedelta

from backend.tests.test_stockwise import client
from app.services.analytics_service import AnalyticsService


class QuantityRow:
    def __init__(self, unit, real, theoretical=0, deviation=0):
        self.unit_of_measure = unit
        self.real_quantity = real
        self.theoretical_quantity = theoretical
        self.deviation = deviation


def test_quantities_are_not_added_across_units():
    grouped = AnalyticsService.group_by_unit(
        [QuantityRow("kg", 2, 1, 1), QuantityRow("L", 5, 4, 1), QuantityRow("kg", 1, 1, 0)]
    )
    totals = {row["unit_of_measure"]: row["real_quantity"] for row in grouped}
    assert totals == {"kg": 3.0, "L": 5.0}


def test_dashboard_does_not_publish_one_mixed_total():
    response = client.get("/api/analytics/dashboard")
    assert response.status_code == 200, response.text
    body = response.json()
    assert "total_consumption" not in body
    assert "consumption_by_unit" in body
    for row in body["consumption_by_unit"]:
        assert row["unit_of_measure"]


def test_low_stock_uses_the_ingredient_threshold():
    name = f"Threshold-{uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/ingredients",
        json={"name": name, "unit_of_measure": "kg", "min_threshold": 5},
    )
    assert created.status_code == 200, created.text
    ingredient_id = created.json()["id"]
    entry = client.post("/api/stocks/entrees", json={"ingredient_id": ingredient_id, "quantity": 4})
    assert entry.status_code == 200, entry.text

    alerts = client.get("/api/stocks/faibles")
    assert alerts.status_code == 200, alerts.text
    matched = [row for row in alerts.json() if row["ingredient_id"] == ingredient_id]
    assert len(matched) == 1
    assert matched[0]["quantity"] == 4
    assert matched[0]["min_threshold"] == 5

    client.post("/api/stocks/entrees", json={"ingredient_id": ingredient_id, "quantity": 3})
    alerts = client.get("/api/stocks/faibles")
    matched = [row for row in alerts.json() if row["ingredient_id"] == ingredient_id]
    assert matched == []


def test_static_lot_routes_are_not_captured_by_the_id_route():
    name = f"LotIngredient-{uuid.uuid4().hex[:8]}"
    ingredient_id = client.post(
        "/api/ingredients",
        json={"name": name, "unit_of_measure": "kg", "min_threshold": 1},
    ).json()["id"]
    expired = (datetime.utcnow() - timedelta(days=2)).isoformat()
    soon = (datetime.utcnow() + timedelta(days=2)).isoformat()
    later = (datetime.utcnow() + timedelta(days=30)).isoformat()
    expired_lot = client.post(
        "/api/lots",
        json={"ingredient_id": ingredient_id, "quantity": 1.5, "expiration_date": expired},
    )
    soon_lot = client.post(
        "/api/lots",
        json={"ingredient_id": ingredient_id, "quantity": 2, "expiration_date": soon},
    )
    later_lot = client.post(
        "/api/lots",
        json={"ingredient_id": ingredient_id, "quantity": 3, "expiration_date": later},
    )
    assert expired_lot.status_code == 200, expired_lot.text
    expired_id = expired_lot.json()["id"]
    soon_id = soon_lot.json()["id"]
    later_id = later_lot.json()["id"]

    expired_response = client.get("/api/lots/expires")
    soon_response = client.get("/api/lots/proches-expiration")
    assert expired_response.status_code == 200, expired_response.text
    assert soon_response.status_code == 200, soon_response.text
    expired_ids = {row["id"] for row in expired_response.json()}
    soon_ids = {row["id"] for row in soon_response.json()}
    assert expired_id in expired_ids
    assert soon_id in soon_ids
    assert later_id not in soon_ids
    assert expired_id not in soon_ids


def test_sales_period_route_is_not_captured_by_the_id_route():
    response = client.get("/api/ventes/periode")
    assert response.status_code == 422
    locations = [item.get("loc", []) for item in response.json()["detail"]]
    assert any(loc[:1] == ["query"] for loc in locations)
    assert not any(loc[:2] == ["path", "sale_id"] for loc in locations)


def test_theoretical_consumption_comes_from_the_recipe_and_does_not_change_stock():
    service_id = client.post(
        "/api/services",
        json={"name": f"Lunch-{uuid.uuid4().hex[:8]}", "description": "Service"},
    ).json()["id"]
    ingredient_id = client.post(
        "/api/ingredients",
        json={"name": f"Rice-{uuid.uuid4().hex[:8]}", "unit_of_measure": "kg", "min_threshold": 1},
    ).json()["id"]
    plat_id = client.post(
        "/api/plats",
        json={"name": f"Bowl-{uuid.uuid4().hex[:8]}", "price": 8, "service_id": service_id, "is_available": True},
    ).json()["id"]
    recipe = client.post(
        "/api/recettes",
        json={
            "plat_id": plat_id,
            "name": "Bowl recipe",
            "details": [{"ingredient_id": ingredient_id, "quantity_required": 0.25, "unit_of_measure": "kg"}],
        },
    )
    assert recipe.status_code == 200, recipe.text
    sale = client.post(
        "/api/ventes",
        json={
            "service_id": service_id,
            "details": [{"plat_id": plat_id, "service_id": service_id, "quantity_sold": 4, "unit_price": 8}],
        },
    )
    assert sale.status_code == 200, sale.text
    theoretical = client.get(f"/api/consommations/theoriques/vente/{sale.json()['id']}")
    assert theoretical.status_code == 200, theoretical.text
    body = theoretical.json()
    assert body["stock_impact"] == "none"
    assert body["lines"][0]["ingredients"][0]["theoretical_quantity"] == 1.0
    stock = client.get(f"/api/stocks/{ingredient_id}")
    assert stock.json()["quantity"] == 0


def test_names_and_units_are_not_guessed():
    from app.ai.mapping import names_match, resolve_identity, units_compatible
    from app.ai.errors import IntegrationError

    assert names_match(" Tomato ", "tomato")
    assert not names_match("Tomato", "Tomato paste")
    assert units_compatible("unit", "pieces")[0] is True
    assert units_compatible("g", "kg")[0] is False

    class Ingredient:
        id = 7
        name = "Tomates"
        unit_of_measure = "kg"

    catalog_product = {"ai_product_id": "ING001", "name": "Tomato", "unit": "kg"}
    try:
        resolve_identity(Ingredient(), "ING001", catalog_product, [])
        raised = False
    except IntegrationError:
        raised = True
    assert raised

    mapped = resolve_identity(
        Ingredient(),
        "ING001",
        catalog_product,
        [
            {
                "ingredient_id": 7,
                "ingredient_name": "Tomates",
                "ai_product_id": "ING001",
                "model_name": "Tomato",
                "confirmed": True,
            }
        ],
    )
    assert mapped["matched_by"] == "confirmed_mapping"


def test_sale_keeps_the_requested_date_and_returns_dish_lines():
    service_id = client.post(
        "/api/services",
        json={"name": f"Counter-{uuid.uuid4().hex[:8]}", "description": "Internal"},
    ).json()["id"]
    ingredient_id = client.post(
        "/api/ingredients",
        json={"name": f"Chicken-{uuid.uuid4().hex[:8]}", "unit_of_measure": "kg", "min_threshold": 1},
    ).json()["id"]
    plat_id = client.post(
        "/api/plats",
        json={"name": f"Sandwich-{uuid.uuid4().hex[:8]}", "price": 35, "service_id": service_id, "is_available": True},
    ).json()["id"]
    recipe = client.post(
        "/api/recettes",
        json={
            "plat_id": plat_id,
            "name": "Sandwich recipe",
            "details": [{"ingredient_id": ingredient_id, "quantity_required": 0.15, "unit_of_measure": "kg"}],
        },
    )
    assert recipe.status_code == 200, recipe.text
    sale = client.post(
        "/api/ventes",
        json={
            "service_id": service_id,
            "sale_date": "2026-11-12T00:00:00",
            "details": [{"plat_id": plat_id, "service_id": service_id, "quantity_sold": 3, "unit_price": 35}],
        },
    )
    assert sale.status_code == 200, sale.text
    body = sale.json()
    assert body["sale_date"].startswith("2026-11-12")
    assert body["total_amount"] == 105
    assert body["details"][0]["plat_id"] == plat_id
    assert body["details"][0]["quantity_sold"] == 3
    assert body["details"][0]["unit_price"] == 35
    assert body["details"][0]["total_amount"] == 105
    theoretical = client.get(f"/api/consommations/theoriques/vente/{body['id']}")
    assert theoretical.status_code == 200, theoretical.text
    assert round(theoretical.json()["lines"][0]["ingredients"][0]["theoretical_quantity"], 6) == 0.45


def test_forecast_product_uses_exact_identity_only():
    from app.ai.mapping import resolve_product_for_ingredient

    class Ingredient:
        def __init__(self, ingredient_id, name, unit):
            self.id = ingredient_id
            self.name = name
            self.unit_of_measure = unit

    products = [
        {"ai_product_id": "ING001", "name": "Tomato", "unit": "kg"},
        {"ai_product_id": "ING036", "name": "Tomato paste", "unit": "kg"},
        {"ai_product_id": "ING021", "name": "Eggs", "unit": "pieces"},
    ]
    tomato = resolve_product_for_ingredient(Ingredient(1, "Tomato", "kg"), products, [])
    assert tomato["ai_product_id"] == "ING001"
    paste = resolve_product_for_ingredient(Ingredient(36, "Tomato paste", "kg"), products, [])
    assert paste["ai_product_id"] == "ING036"
    eggs = resolve_product_for_ingredient(Ingredient(4, "Eggs", "unit"), products, [])
    assert eggs["ai_product_id"] == "ING021"
    assert resolve_product_for_ingredient(Ingredient(1, "Tomato", "kg"), products, [])["ai_product_id"] != "ING036"
    assert resolve_product_for_ingredient(Ingredient(99, "Saffron", "kg"), products, []) is None
    ambiguous = products + [{"ai_product_id": "ING099", "name": "Tomato", "unit": "kg"}]
    assert resolve_product_for_ingredient(Ingredient(1, "Tomato", "kg"), ambiguous, []) is None
    confirmed = resolve_product_for_ingredient(
        Ingredient(8, "Tomates", "kg"),
        products,
        [{
            "ingredient_id": 8,
            "ingredient_name": "Tomates",
            "ai_product_id": "ING001",
            "model_name": "Tomato",
            "confirmed": True,
        }],
    )
    assert confirmed["ai_product_id"] == "ING001"


def test_quality_product_requires_both_models_and_exact_identity():
    from app.ai.mapping import quality_identity_products, resolve_product_for_ingredient

    class Ingredient:
        def __init__(self, ingredient_id, name, unit):
            self.id = ingredient_id
            self.name = name
            self.unit_of_measure = unit

    demand = [
        {"ai_product_id": "ING001", "name": "Tomato", "unit": "kg"},
        {"ai_product_id": "ING021", "name": "Eggs", "unit": "pieces"},
        {"ai_product_id": "ING099", "name": "Saffron", "unit": "kg"},
    ]
    quality = [
        {"ai_product_id": "ING001", "name": "Tomato", "category": "vegetable"},
        {"ai_product_id": "ING021", "name": "Eggs", "category": "dairy"},
        {"ai_product_id": "ING050", "name": "Saffron", "category": "spice"},
        {"ai_product_id": "ING001", "name": "Tomato"},
    ]
    products = quality_identity_products(demand, quality[:3])
    assert [item["ai_product_id"] for item in products] == ["ING001", "ING021"]
    assert resolve_product_for_ingredient(Ingredient(7, "Tomato", "kg"), products, [])["ai_product_id"] == "ING001"
    assert resolve_product_for_ingredient(Ingredient(1, "Saffron", "kg"), products, []) is None
    assert resolve_product_for_ingredient(Ingredient(4, "Eggs", "unit"), products, [])["ai_product_id"] == "ING021"
    mismatched = quality_identity_products(
        demand,
        [{"ai_product_id": "ING001", "name": "Tomate", "category": "vegetable"}],
    )
    assert mismatched == []


def test_requested_delivery_stays_separate_from_the_forecast_start():
    from datetime import date

    from app.ai.integration import assess_requested_delivery, lots_hold_usable_stock

    start = date(2026, 11, 12)
    inside = assess_requested_delivery(start, date(2026, 11, 14))
    assert inside["inside_horizon"] is True
    assert inside["forecast_start"] == "2026-11-12"
    assert inside["requested_delivery_date"] == "2026-11-14"
    assert inside["forecast_start"] != inside["requested_delivery_date"]
    before = assess_requested_delivery(start, date(2026, 11, 11))
    after = assess_requested_delivery(start, date(2026, 11, 19))
    assert before["inside_horizon"] is False
    assert after["inside_horizon"] is False
    assert "not used as the forecast start" in after["message"]

    class Lot:
        def __init__(self, quantity):
            self.quantity = quantity

    assert lots_hold_usable_stock([Lot(0), Lot(1.5)]) is True
    assert lots_hold_usable_stock([Lot(0), Lot(None)]) is False
