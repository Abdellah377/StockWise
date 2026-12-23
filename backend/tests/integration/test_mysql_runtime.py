"""Opt-in smoke tests for a disposable, migrated MySQL database."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_MYSQL_INTEGRATION") != "1",
    reason="requires an explicitly selected disposable MySQL database",
)


def test_mysql_crud_foreign_keys_and_unconfigured_assistant():
    from app.core.configuration import settings
    from app.core.security import create_access_token
    from app.database import engine
    from app.main import app
    from app.models.stock import Stock

    name = f"MySQL smoke {uuid.uuid4().hex}"
    with TestClient(app) as client:
        token, _ = create_access_token(settings.admin_username)
        client.headers.update({"Authorization": f"Bearer {token}"})
        created = client.post(
            "/api/ingredients",
            json={"name": name, "unit_of_measure": "kg", "min_threshold": 1.25},
        )
        assert created.status_code == 200, created.text
        ingredient_id = created.json()["id"]

        updated = client.put(
            f"/api/ingredients/{ingredient_id}",
            json={"min_threshold": 2.5},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["min_threshold"] == 2.5

        stock = client.post(
            "/api/stocks/entrees",
            json={"ingredient_id": ingredient_id, "quantity": 3.75},
        )
        assert stock.status_code == 200, stock.text

        assistant = client.post(
            "/api/assistant/chat", json={"message": "What should I buy?"}
        )
        assert assistant.status_code == 503
        assert "not configured" in assistant.json()["detail"].lower()

    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                insert(Stock),
                {"ingredient_id": 2_147_483_647, "quantity": 1.0},
            )


def test_mysql_lstm_xgboost_and_optimizer_paths():
    from app.core.configuration import settings
    from app.core.security import create_access_token
    from app.main import app

    # This smoke test runs the V6 simulation environment explicitly.
    settings.forecast_data_source = "simulation"

    # ING001 is explicitly mapped to Tomato by the existing model-safety checks.
    ingredient_name = "Tomato"
    with TestClient(app) as client:
        token, _ = create_access_token(settings.admin_username)
        client.headers.update({"Authorization": f"Bearer {token}"})
        ingredient = client.post(
            "/api/ingredients",
            json={
                "name": ingredient_name,
                "category": "test",
                "unit_of_measure": "kg",
                "min_threshold": 1,
            },
        )
        assert ingredient.status_code == 200, ingredient.text
        ingredient_id = ingredient.json()["id"]

        forecast = client.post(
            "/api/predictions/generate",
            json={
                "ingredient_id": ingredient_id,
                "ai_product_id": "ING001",
                "save": False,
            },
        )
        assert forecast.status_code == 200, forecast.text
        forecast_body = forecast.json()
        daily = forecast_body["forecast"]["daily_predictions"]
        assert len(daily) == 7

        lot = client.post(
            "/api/lots",
            json={
                "ingredient_id": ingredient_id,
                "quantity": 4,
                "expiration_date": "2027-02-01T00:00:00",
                "supplier": "Disposable MySQL fixture",
            },
        )
        assert lot.status_code == 200, lot.text
        quality = client.post(
            f"/api/lots/{lot.json()['id']}/estimate-quality",
            json={
                "ai_product_id": "ING001",
                "assessment_date": "2026-12-15",
                "supplier_reported_age_days": 2,
                "freshness_score_1_to_5": 4,
                "intake_temperature_c": 8.5,
                "packaging_type": "cardboard",
                "save_on_lot": False,
            },
        )
        assert quality.status_code == 200, quality.text
        assert quality.json()["estimate"]["prediction_type"] == "estimated_quality_life"

        optimizer = client.post(
            "/api/optimisations/generate",
            json={
                "ingredient_id": ingredient_id,
                "ai_product_id": "ING001",
                "planning_start_date": forecast_body["forecast"]["forecast_start_date"],
                "daily_predictions": daily,
                "safety_stock": 1,
                "closed_weekdays": [],
                "use_lot_quantities": False,
                "save": False,
                "suppliers": [
                    {"supplier_name": "Disposable supplier", "unit_price": 12, "lead_time_days": 1}
                ],
                "incoming_deliveries": [],
            },
        )
        assert optimizer.status_code == 200, optimizer.text
        assert optimizer.json()["recommendation_result"]["recommendation"]["quantity"] >= 0
