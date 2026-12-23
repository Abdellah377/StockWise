"""Assistant V2 contracts: deterministic workflows, components, memory and isolation."""

from __future__ import annotations

import json

import pytest

from app.ai.assistant import agent, tools
from app.ai.errors import IntegrationError
from app.core.configuration import settings
from app.models.resultat_optimisation import OptimizationResult
from app.repositories.assistant_repository import AssistantRepository
from backend.tests.test_stockwise import TestingSessionLocal, client

REFERENCE_DAILY = [7.721, 8.948, 9.928, 9.187, 6.714, 0.0, 6.678]


def _chat(message, conversation_id=None):
    return client.post(
        "/api/assistant/chat",
        json={"message": message, "conversation_id": conversation_id},
    )


def _component(body, component_type):
    return next(item for item in body["components"] if item["type"] == component_type)


def _ensure_tomato_stock(quantity=3.0):
    found = client.get("/api/ingredients/search", params={"name": "Tomato"})
    rows = [item for item in found.json() if item["name"] == "Tomato"]
    ingredient = rows[0] if rows else client.post(
        "/api/ingredients",
        json={"name": "Tomato", "category": "Vegetables", "unit_of_measure": "kg", "min_threshold": 5},
    ).json()
    stock = client.get(f"/api/stocks/{ingredient['id']}")
    if stock.status_code == 200 and (stock.json().get("quantity") or 0) == 0:
        client.post("/api/stocks/entrees", json={"ingredient_id": ingredient["id"], "quantity": quantity})
    return ingredient


def test_complete_simulated_purchasing_plan(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    db = TestingSessionLocal()
    try:
        before = db.query(OptimizationResult).count()
    finally:
        db.close()
    response = _chat("What should I buy this week?")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["simulation"] is True
    plan = _component(body, "purchasing_plan")["data"]
    assert plan["simulation"] is True
    assert plan["summary"]["ingredients_considered"] == 41
    assert plan["summary"]["ingredients_calculated"] == 41
    assert len(plan["items"]) == 41
    assert plan["forecast_start_date"] == "2026-01-01"
    assert "simulated" in body["reply"].lower()
    assert "which ingredients" not in body["reply"].lower()
    db = TestingSessionLocal()
    try:
        assert db.query(OptimizationResult).count() == before
    finally:
        db.close()


def test_reference_forecast_component(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    response = _chat("Forecast tomato demand.")
    assert response.status_code == 200, response.text
    body = response.json()
    forecast = _component(body, "demand_forecast")["data"]
    assert forecast["ingredient_name"] == "Tomato"
    assert forecast["unit"] == "kg"
    assert forecast["forecast_start_date"] == "2026-01-01"
    assert forecast["weekly_total"] == pytest.approx(49.176, abs=1e-9)
    assert [row["quantity"] for row in forecast["daily_predictions"]] == REFERENCE_DAILY
    assert forecast["daily_predictions"][5] == {"date": "2026-01-06", "quantity": 0.0}
    assert forecast["model_version"] == "lstm-demand-v6-multi-core"
    assert forecast["provenance"] == "simulation"
    assert "49.176" in body["reply"]


def test_comparison_and_shortage_components(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    comparison = _chat("Compare tomato and potato demand.")
    assert comparison.status_code == 200, comparison.text
    data = _component(comparison.json(), "demand_comparison")["data"]
    assert [item["ingredient_name"] for item in data["items"]] == ["Tomato", "Potato"]
    assert all(len(item["daily_predictions"]) == 7 for item in data["items"])

    shortage = _chat("Which ingredients may run out?")
    assert shortage.status_code == 200, shortage.text
    risk = _component(shortage.json(), "stock_risk")["data"]
    assert risk["simulation"] is True
    assert len(risk["items"]) > 0


def test_expiry_inventory_sales_and_recipes(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    _ensure_tomato_stock(3.0)

    expiry = _chat("Which ingredients expire soon?")
    assert expiry.status_code == 200, expiry.text
    assert _component(expiry.json(), "expiring_lots")["data"]["within_days"] == 7

    inventory = _chat("Check my inventory.")
    assert inventory.status_code == 200, inventory.text
    rows = _component(inventory.json(), "inventory_table")["data"]["items"]
    assert any(row["ingredient_name"] == "Tomato" for row in rows)

    popular = _chat("What were my most popular dishes?")
    assert popular.status_code == 200, popular.text
    assert isinstance(_component(popular.json(), "popular_dishes")["data"]["items"], list)

    sales = _chat("What is the current sales revenue?")
    assert sales.status_code == 200, sales.text
    assert _component(sales.json(), "sales_trend")["data"]["total"] >= 0

    recipes = _chat("What are the ingredients of a recipe?")
    assert recipes.status_code == 200, recipes.text


def test_french_plan_and_forecast(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    plan = _chat("Quels ingrédients dois-je acheter cette semaine ?")
    assert plan.status_code == 200, plan.text
    assert _component(plan.json(), "purchasing_plan")["data"]["summary"]["ingredients_calculated"] == 41
    assert "Plan d'achat" in plan.json()["reply"]

    forecast = _chat("Quelle est la demande de tomate ?")
    assert forecast.status_code == 200, forecast.text
    assert _component(forecast.json(), "demand_forecast")["data"]["weekly_total"] == pytest.approx(49.176)


def test_followups_use_context_and_safety_stock(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    plan = _chat("What should I buy this week?")
    assert plan.status_code == 200, plan.text
    conversation_id = plan.json()["conversation_id"]

    safety = _chat("What if I want 2 kg of additional safety stock for Tomato?", conversation_id)
    assert safety.status_code == 200, safety.text
    recommendation = _component(safety.json(), "purchasing_recommendation")["data"]
    assert recommendation["ingredient_name"] == "Tomato"
    assert recommendation["safety_stock"] == 2.0
    assert recommendation["recommended_quantity"] == pytest.approx(42.324, abs=1e-6)

    why = _chat("Why do you recommend that purchasing quantity?", conversation_id)
    assert why.status_code == 200, why.text
    assert "Tomato" in why.json()["reply"]

    delivery = _chat("What if my delivery arrives in three days?", conversation_id)
    assert delivery.status_code == 200, delivery.text
    assert "does not shift" in delivery.json()["reply"]

    forecast = _chat("Forecast tomato demand.", conversation_id)
    assert forecast.status_code == 200, forecast.text
    follow_up = _chat("What about the ingredient we just discussed?", conversation_id)
    assert follow_up.status_code == 200, follow_up.text
    assert _component(follow_up.json(), "demand_forecast")["data"]["ingredient_name"] == "Tomato"


def test_conversation_persistence_and_ownership(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    response = _chat("Forecast tomato demand.")
    assert response.status_code == 200, response.text
    conversation_id = response.json()["conversation_id"]

    detail = client.get(f"/api/assistant/conversations/{conversation_id}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["message_count"] == 2
    assert [message["role"] for message in body["messages"]] == ["user", "assistant"]
    assert body["messages"][1]["components"][0]["type"] == "demand_forecast"

    db = TestingSessionLocal()
    try:
        repo = AssistantRepository(db)
        assert repo.get_conversation(conversation_id, "someone-else") is None
        assert repo.get_conversation(conversation_id, "local-development") is not None
    finally:
        db.close()

    listing = client.get("/api/assistant/conversations")
    assert listing.status_code == 200
    assert any(row["id"] == conversation_id for row in listing.json()["conversations"])

    deleted = client.delete(f"/api/assistant/conversations/{conversation_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/assistant/conversations/{conversation_id}").status_code == 404


def test_unknown_conversation_is_not_reused(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    response = _chat("Forecast tomato demand.", "00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_unavailable_forecast_date_is_reported(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    response = _chat("Forecast tomato demand for 2020-01-01.")
    assert response.status_code == 200, response.text
    assert "2024-01-01" in response.json()["reply"]
    assert response.json()["components"] == []


def test_simulation_cannot_become_operational(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    ingredient = _ensure_tomato_stock(3.0)
    purchase = client.post(
        "/api/optimisations/generate",
        json={
            "ingredient_id": ingredient["id"],
            "ai_product_id": "ING001",
            "planning_start_date": "2026-01-01",
            "daily_predictions": [
                {"date": f"2026-01-0{index}", "quantity": 1.0} for index in range(1, 8)
            ],
            "forecast_provenance": "simulation",
            "save": False,
        },
    )
    assert purchase.status_code == 422
    assert purchase.json()["detail"]["code"] == "simulation_not_purchasable"

    saved = client.post(
        "/api/predictions/generate",
        json={"ingredient_id": ingredient["id"], "ai_product_id": "ING001", "save": True},
    )
    assert saved.status_code == 422
    assert saved.json()["detail"]["code"] == "simulation_not_savable"


def test_llm_contradiction_is_replaced_by_tool_summary(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    replies = []

    def fake_complete(messages, tool_definitions):
        if not any(message.get("role") == "tool" for message in messages):
            return {
                "content": "",
                "tool_calls": [
                    {"id": "call-1", "name": "get_demand_forecast", "arguments": {"ingredient_name": "Tomato"}}
                ],
            }
        replies.append(messages)
        return {"content": "I couldn't find tomato in the records.", "tool_calls": []}

    monkeypatch.setattr(agent, "complete", fake_complete)
    response = _chat("Use your tools to fetch tomato.")
    assert response.status_code == 200, response.text
    body = response.json()
    assert "49.176" in body["reply"]
    assert "couldn't find" not in body["reply"]
    assert _component(body, "demand_forecast")["data"]["weekly_total"] == pytest.approx(49.176)


def test_tool_argument_validation_and_unknown_tool():
    db = TestingSessionLocal()
    try:
        invalid = tools.run_tool(db, "get_demand_forecast", {"forecast_start_date": "not-a-date"})
        assert invalid["ok"] is False
        unknown = tools.run_tool(db, "drop_database", {})
        assert unknown["ok"] is False
        assert "not allowed" in unknown["message"]
    finally:
        db.close()


def test_provider_failure_is_controlled(monkeypatch):
    monkeypatch.setattr(settings, "forecast_data_source", "simulation")
    monkeypatch.setattr(settings, "assistant_provider", "ollama")
    monkeypatch.setattr(settings, "assistant_model", "test-model")
    monkeypatch.setattr(settings, "assistant_base_url", "http://127.0.0.1:11434/v1")

    def fail(messages, tool_definitions):
        raise IntegrationError(503, "The language model could not be reached. No quantity was calculated.")

    monkeypatch.setattr(agent, "complete", fail)
    response = _chat("Please greet me in a friendly sentence.")
    assert response.status_code == 503
    assert "No quantity" in response.json()["detail"]
