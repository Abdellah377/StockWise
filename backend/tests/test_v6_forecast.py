"""End-to-end tests for the single V6 demand pipeline.

These tests exercise the real V6 bridge and the three checkpoints on CPU. The
simulation environment is selected explicitly, exactly like the application
requires; no test silently mixes synthetic and operational records.
"""

from __future__ import annotations

import csv
import json
import sqlite3
import subprocess
from pathlib import Path

import pytest

from app.ai.assistant import tools
from app.ai.mapping import units_compatible
from app.ai.runtime import AI_ROOT, V6_SCRIPT
from app.core.configuration import settings
from app.models.resultat_optimisation import OptimizationResult
from backend.tests.test_stockwise import TestingSessionLocal, client

REFERENCE_DAILY = [7.721, 8.948, 9.928, 9.187, 6.714, 0.000, 6.678]
REFERENCE_DATES = [
    "2026-01-01",
    "2026-01-02",
    "2026-01-03",
    "2026-01-04",
    "2026-01-05",
    "2026-01-06",
    "2026-01-07",
]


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


def _forecast_body(ingredient_id, **overrides):
    body = {
        "ingredient_id": ingredient_id,
        "ai_product_id": "ING001",
        "save": False,
    }
    body.update(overrides)
    return body


def test_v6_catalog_is_complete_and_compatible_with_the_operational_catalog():
    response = client.get("/api/predictions/catalog")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["lstm_available"] is True
    assert body["lstm_model_version"] == "lstm-demand-v6-multi-core"
    assert body["lookback"] == 14
    assert body["horizon"] == 7
    assert body["closed_weekdays"] == [1]
    products = body["products"]
    assert len(products) == 41
    ids = [item["ai_product_id"] for item in products]
    assert ids == sorted(ids)
    assert len(set(ids)) == 41
    simulation = body["simulation"]
    assert simulation["store"] == "SIM001"
    assert simulation["first_forecast_start_date"] == "2024-01-01"
    assert simulation["last_forecast_start_date"] == "2026-01-01"

    catalog_db = Path(__file__).resolve().parents[1] / "stockwise_integrated.db"
    if not catalog_db.is_file():
        pytest.skip("operational catalog fixture database is not available")
    connection = sqlite3.connect(f"file:{catalog_db.as_posix()}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT name, unit_of_measure FROM ingredients ORDER BY name"
        ).fetchall()
    finally:
        connection.close()
    assert len(rows) == 41
    model_by_name = {item["name"]: item for item in products}
    for name, backend_unit in rows:
        assert name in model_by_name, name
        compatible, _note = units_compatible(backend_unit, model_by_name[name]["model_unit"])
        assert compatible, (name, backend_unit, model_by_name[name]["model_unit"])


def test_v6_reference_prediction_for_ing001(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    tomato = _ingredient("Tomato", "kg")
    response = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], forecast_start_date="2026-01-01"),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    forecast = body["forecast"]
    assert forecast["product_id"] == "ING001"
    assert forecast["product_name"] == "Tomato"
    assert forecast["unit"] == "kg"
    assert forecast["model_version"] == "lstm-demand-v6-multi-core"
    assert forecast["forecast_start_date"] == "2026-01-01"
    assert [row["date"] for row in forecast["daily_predictions"]] == REFERENCE_DATES
    assert [round(row["quantity"], 3) for row in forecast["daily_predictions"]] == REFERENCE_DAILY
    assert forecast["weekly_total"] == pytest.approx(49.176, abs=1e-9)
    # Tuesday closure is learned from the training range and becomes an exact zero.
    assert forecast["daily_predictions"][5]["quantity"] == 0.0
    provenance = body["provenance"]
    assert provenance["source"] == "simulation"
    assert provenance["synthetic"] is True
    assert provenance["store"] == "SIM001"
    assert provenance["forecast_origin"] == "2025-12-31"
    assert body["demo_data"] is True


def test_v6_defaults_to_the_latest_simulation_origin_and_is_deterministic(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    tomato = _ingredient("Tomato", "kg")
    first = client.post("/api/predictions/generate", json=_forecast_body(tomato["id"]))
    second = client.post("/api/predictions/generate", json=_forecast_body(tomato["id"]))
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    first_body = first.json()["forecast"]
    second_body = second.json()["forecast"]
    assert first_body["forecast_start_date"] == "2026-01-01"
    assert first_body == second_body


def test_v6_rejects_unknown_products_and_invalid_dates(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    tomato = _ingredient("Tomato", "kg")
    unknown = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], ai_product_id="ING999"),
    )
    assert unknown.status_code == 422, unknown.text
    out_of_range = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], forecast_start_date="2020-01-01"),
    )
    assert out_of_range.status_code == 422, out_of_range.text
    malformed = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], forecast_start_date="not-a-date"),
    )
    assert malformed.status_code == 422, malformed.text
    assert "YYYY-MM-DD" in str(malformed.json())


def test_v6_simulation_forecasts_cannot_be_saved(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    tomato = _ingredient("Tomato", "kg")
    response = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], save=True),
    )
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "simulation_not_savable"


def test_operational_mode_requires_an_explicit_supported_store(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "operational")
    monkeypatch.setattr(settings, "forecast_store_id", "")
    tomato = _ingredient("Tomato", "kg")
    missing = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], forecast_start_date="2026-01-01"),
    )
    assert missing.status_code == 422, missing.text
    assert missing.json()["detail"]["code"] == "operational_store_not_configured"
    assert "SIM001" in missing.json()["detail"]["supported_bundle_stores"]

    monkeypatch.setattr(settings, "forecast_store_id", "REAL001")
    unknown = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], forecast_start_date="2026-01-01"),
    )
    assert unknown.status_code == 422, unknown.text
    detail = unknown.json()["detail"]
    assert detail["code"] == "unknown_operational_store"
    assert detail["store_id"] == "REAL001"
    assert "cannot be renamed" in detail["message"]


def test_operational_missing_history_is_explicit_and_actionable(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "operational")
    monkeypatch.setattr(settings, "forecast_store_id", "SIM001")
    catalog = client.get("/api/predictions/catalog").json()
    for product in catalog["products"]:
        backend_unit = "unit" if product["model_unit"] == "pieces" else product["model_unit"]
        _ingredient(product["name"], backend_unit)
    tomato = _ingredient("Tomato", "kg")
    response = client.post(
        "/api/predictions/generate",
        json=_forecast_body(tomato["id"], forecast_start_date="2026-01-01"),
    )
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "operational_history_unavailable"
    assert detail["required"]["fit_start"] == "2021-01-01"
    assert detail["required"]["calendar_days"] == 1826
    assert detail["required"]["customer_counts"] is True
    codes = {issue["code"] for issue in detail["issues"]}
    assert "missing_consumption_history" in codes
    assert "missing_customer_counts" in codes
    assert "no value was padded" in detail["message"].lower()


def test_simulation_forecasts_cannot_drive_purchasing(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    tomato = _ingredient("Tomato", "kg")
    recommendation = client.post(
        "/api/optimisations/recommend",
        json={"ingredient_id": tomato["id"], "requested_delivery_date": "2026-01-03"},
    )
    assert recommendation.status_code == 422, recommendation.text
    assert recommendation.json()["detail"]["code"] == "simulation_not_purchasable"

    purchase = client.post(
        "/api/optimisations/generate",
        json={
            "ingredient_id": tomato["id"],
            "ai_product_id": "ING001",
            "planning_start_date": "2026-01-01",
            "daily_predictions": [
                {"date": day, "quantity": 1.0} for day in REFERENCE_DATES
            ],
            "forecast_provenance": "simulation",
            "save": False,
        },
    )
    assert purchase.status_code == 422, purchase.text
    assert purchase.json()["detail"]["code"] == "simulation_not_purchasable"


def test_assistant_marks_simulation_forecasts(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    _ingredient("Tomato", "kg")
    db = TestingSessionLocal()
    try:
        result = tools.get_demand_forecast(db, {"ingredient_name": "Tomato"})
    finally:
        db.close()
    assert result["ok"] is True, result
    assert result["record_type"] == "lstm_forecast"
    assert result["synthetic"] is True
    assert result["data_provenance"]["source"] == "simulation"
    forecast = result["forecasts"][0]
    assert len(forecast["daily_predictions"]) == 7
    assert "simulation" in result["reply"].lower()
    assert result["components"][0]["type"] == "demand_forecast"


def test_assistant_reports_missing_operational_history_requirements(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "operational")
    monkeypatch.setattr(settings, "forecast_store_id", "")
    _ingredient("Tomato", "kg")
    db = TestingSessionLocal()
    try:
        result = tools.get_demand_forecast(
            db, {"ingredient_name": "Tomato", "forecast_start_date": "2026-01-01"}
        )
    finally:
        db.close()
    assert result["ok"] is False
    assert "FORECAST_STORE_ID" in result["message"]
    assert "never renamed" in result["message"]


def test_assistant_simulation_purchasing_plan_is_isolated(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    db = TestingSessionLocal()
    try:
        before = db.query(OptimizationResult).count()
        result = tools.get_purchasing_plan(db, {})
        after = db.query(OptimizationResult).count()
    finally:
        db.close()
    assert result["ok"] is True
    assert result["simulation"] is True
    plan = result["components"][0]["data"]
    assert plan["simulation"] is True
    assert plan["summary"]["ingredients_calculated"] == 41
    assert after == before


def test_v6_operational_bridge_accepts_the_14_column_contract():
    """The operational path works when a complete 14-column history is supplied.

    The rows come from the shipped SIM001 fixture only to exercise the contract
    at an early origin; the test never mixes them with real operational rows.
    """
    dataset = AI_ROOT / "data" / "stockwise_v6_sim001_2021_2025.csv"
    origin = "2021-03-11"
    rows = []
    with dataset.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["DATE"] > origin:
                continue
            rows.append(
                {
                    "DATE": row["DATE"],
                    "RESTAURANT_ID": row["RESTAURANT_ID"],
                    "PRODUCT_ID": row["PRODUCT_ID"],
                    "PRODUCT_NAME": row["PRODUCT_NAME"],
                    "CATEGORY": row["CATEGORY"],
                    "UNIT": row["UNIT"],
                    "DAY_OF_WEEK": int(row["DAY_OF_WEEK"]),
                    "MONTH": int(row["MONTH"]),
                    "YEAR": int(row["YEAR"]),
                    "IS_WEEKEND": int(row["IS_WEEKEND"]),
                    "CUSTOMER_COUNT": int(row["CUSTOMER_COUNT"]),
                    "PREDICTED_NEXT_QUALITY_LIMIT_DATE": row["PREDICTED_NEXT_QUALITY_LIMIT_DATE"],
                    "QUOTED_SUPPLIER_UNIT_PRICE_MAD": float(row["QUOTED_SUPPLIER_UNIT_PRICE_MAD"]),
                    "DAILY_QUANTITY_USED": float(row["DAILY_QUANTITY_USED"]),
                }
            )
    assert len(rows) == 70 * 41
    request = {
        "mode": "predict",
        "source": "operational",
        "store": "SIM001",
        "product_id": "ING001",
        "forecast_start_date": "2021-03-12",
        "history": rows,
    }
    completed = subprocess.run(
        [settings.lstm_python, str(V6_SCRIPT)],
        input=json.dumps(request).encode("utf-8"),
        capture_output=True,
        cwd=str(AI_ROOT),
        timeout=240,
        check=False,
    )
    payload = json.loads(completed.stdout.decode("utf-8"))
    assert payload["ok"] is True, payload
    result = payload["result"]
    assert result["data_provenance"]["source"] == "operational"
    assert result["data_provenance"]["synthetic"] is False
    assert result["forecast_start_date"] == "2021-03-12"
    assert [row["date"] for row in result["daily_predictions"]] == [
        "2021-03-12", "2021-03-13", "2021-03-14", "2021-03-15",
        "2021-03-16", "2021-03-17", "2021-03-18",
    ]
    assert result["daily_predictions"][4]["quantity"] == 0.0  # Tuesday closure
    assert result["weekly_total"] == pytest.approx(
        sum(row["quantity"] for row in result["daily_predictions"]), abs=1e-9
    )
