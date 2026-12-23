import uuid

from app.core.configuration import settings
from backend.tests.test_stockwise import client


def _ingredient(name, unit):
    found = client.get("/api/ingredients/search", params={"name": name})
    assert found.status_code == 200, found.text
    for item in found.json():
        if item["name"] == name and item["unit_of_measure"] == unit:
            return item
    created = client.post(
        "/api/ingredients",
        json={"name": name, "category": "test", "unit_of_measure": unit, "min_threshold": 1},
    )
    assert created.status_code == 200, created.text
    return created.json()


def test_v6_forecast_optimizer_and_quality_model(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    tomato = _ingredient("Tomato", "kg")
    forecast = client.post(
        "/api/predictions/generate",
        json={
            "ingredient_id": tomato["id"],
            "ai_product_id": "ING001",
            "save": False,
        },
    )
    assert forecast.status_code == 200, forecast.text
    body = forecast.json()
    assert body["estimated"] is True
    assert body["demo_data"] is True
    assert body["history_source"] == "simulation"
    assert body["provenance"]["synthetic"] is True
    daily = body["forecast"]["daily_predictions"]
    assert len(daily) == 7
    assert body["forecast"]["unit"] == "kg"
    assert body["forecast"]["product_id"] == "ING001"
    assert body["forecast"]["model_version"] == "lstm-demand-v6-multi-core"
    weekly = round(sum(item["quantity"] for item in daily), 3)
    assert abs(weekly - body["forecast"]["weekly_total"]) < 0.001

    lot = client.post(
        "/api/lots",
        json={
            "ingredient_id": tomato["id"],
            "quantity": 4,
            "expiration_date": "2026-12-01T00:00:00",
            "supplier": "Test supplier",
        },
    )
    assert lot.status_code == 200, lot.text
    official = lot.json()["expiration_date"]
    estimate = client.post(
        f"/api/lots/{lot.json()['id']}/estimate-quality",
        json={
            "ai_product_id": "ING001",
            "assessment_date": "2026-11-11",
            "supplier_reported_age_days": 2,
            "freshness_score_1_to_5": 4,
            "intake_temperature_c": 8.5,
            "packaging_type": "cardboard",
            "save_on_lot": True,
        },
    )
    assert estimate.status_code == 200, estimate.text
    quality = estimate.json()
    assert quality["estimated"] is True
    assert quality["estimate"]["prediction_type"] == "estimated_quality_life"
    assert "official expiration" in quality["estimate"]["disclaimer"].lower() or "not an official" in quality["estimate"]["disclaimer"].lower()
    assert quality["official_expiration_date"].startswith("2026-12-01")
    assert quality["estimate"]["estimated_quality_limit_date"] != quality["official_expiration_date"][:10]
    refreshed = client.get(f"/api/lots/{lot.json()['id']}")
    assert refreshed.json()["expiration_date"] == official
    assert refreshed.json()["estimated_limit_date"]

    purchase = client.post(
        "/api/optimisations/generate",
        json={
            "ingredient_id": tomato["id"],
            "ai_product_id": "ING001",
            "planning_start_date": body["forecast"]["forecast_start_date"],
            "daily_predictions": daily,
            "safety_stock": 1,
            "closed_weekdays": [],
            "use_lot_quantities": False,
            "save": False,
            "suppliers": [{"supplier_name": f"Supplier-{uuid.uuid4().hex[:4]}", "unit_price": 12, "lead_time_days": 1}],
            "incoming_deliveries": [],
        },
    )
    assert purchase.status_code == 200, purchase.text
    recommendation = purchase.json()
    assert recommendation["order_created"] is False
    assert recommendation["stock_source"] == "aggregate_stock"
    assert recommendation["recommendation_result"]["recommendation"]["purchase_needed"] in (True, False)
    quantity = recommendation["recommendation_result"]["recommendation"]["quantity"]
    assert quantity >= 0
