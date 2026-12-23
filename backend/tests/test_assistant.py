"""Assistant tests. Language-model calls are mocked. Optimizer numbers are not invented here."""

import uuid

from app.ai.assistant import agent
from app.ai.assistant.tools import get_inventory, get_quality_life, run_tool
from app.core.configuration import settings
from tests.test_stockwise import TestingSessionLocal, client


def _session():
    return TestingSessionLocal()


def test_unconfigured_assistant_does_not_invent_a_recommendation(monkeypatch):
    monkeypatch.setattr(settings, "assistant_provider", "")
    monkeypatch.setattr(settings, "assistant_model", "")
    monkeypatch.setattr(settings, "assistant_api_key", "")
    response = client.post("/api/assistant/chat", json={"message": "Hello, can you help me?"})
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()
    assert "recommendations" not in response.json()


def test_inventory_tool_reads_a_created_stock_record():
    ingredient_name = f"Assistant basil {uuid.uuid4().hex[:8]}"
    created = client.post("/api/ingredients", json={"name": ingredient_name, "unit_of_measure": "kg", "min_threshold": 1})
    assert created.status_code == 200, created.text
    ingredient_id = created.json()["id"]
    assert client.post("/api/stocks/entrees", json={"ingredient_id": ingredient_id, "quantity": 2.5}).status_code == 200
    db = _session()
    try:
        result = get_inventory(db, {"ingredient_name": ingredient_name})
    finally:
        db.close()
    assert result["ok"] is True
    row = result["ingredients"][0]
    assert row["ingredient_name"] == ingredient_name
    assert row["stock"] == 2.5
    assert row["unit"] == "kg"
    assert row["status"] in {"ok", "low"}
    assert "ai_product_id" not in row


def test_unknown_ingredient_is_not_replaced():
    db = _session()
    try:
        result = get_inventory(db, {"ingredient_name": "Not a stockwise ingredient"})
    finally:
        db.close()
    assert result["ok"] is False
    assert "named exactly" in result["message"]


def test_quality_tool_asks_for_missing_assessment_values():
    ingredient_name = f"Assistant chicken {uuid.uuid4().hex[:8]}"
    created = client.post("/api/ingredients", json={"name": ingredient_name, "unit_of_measure": "kg", "min_threshold": 1})
    assert created.status_code == 200, created.text
    ingredient_id = created.json()["id"]
    lot = client.post("/api/lots", json={"ingredient_id": ingredient_id, "quantity": 1, "expiration_date": "2026-12-01T00:00:00"})
    assert lot.status_code == 200, lot.text
    db = _session()
    try:
        result = get_quality_life(db, {"ingredient_name": ingredient_name})
    finally:
        db.close()
    assert result["record_type"] == "stored_quality"
    assert "freshness_score_1_to_5" in result["missing_features"]
    assert result["lots"][0]["official_expiration"] == "2026-12-01"
    assert result["new_estimate"] is None


def test_chat_explains_optimizer_output_without_changing_it(monkeypatch):
    calls = []
    ingredient_name = f"Assistant tomato {uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/ingredients",
        json={"name": ingredient_name, "unit_of_measure": "kg", "min_threshold": 1},
    )
    assert created.status_code == 200, created.text

    def fake_complete(messages, tools):
        calls.append(messages)
        if not any(message.get("role") == "tool" for message in messages):
            return {
                "content": "",
                "tool_calls": [{
                    "id": "call-1",
                    "name": "generate_purchase_recommendation",
                    "arguments": {"ingredient_name": ingredient_name, "requested_delivery_date": "2026-11-14"},
                }],
            }
        return {"content": "The optimizer recommends 4.5 kg of Tomato.", "tool_calls": []}

    def fake_recommend(db, payload):
        assert payload.requested_delivery_date == "2026-11-14"
        return {
            "ingredient_name": "Tomato",
            "unit": "kg",
            "usable_stock": 2.5,
            "predicted_demand": 10,
            "recommended_quantity": 4.5,
            "requested_delivery_date": "2026-11-14",
            "estimated_cost": None,
            "explanation": "Optimizer explanation.",
            "warnings": ["No supplier price is recorded."],
            "delivery_note": "Inside the forecast week.",
            "stock_note": "Lots were used.",
            "cost_note": "No price.",
        }

    monkeypatch.setattr(agent, "complete", fake_complete)
    monkeypatch.setattr("app.ai.assistant.tools.integration.recommend_for_manager", fake_recommend)
    monkeypatch.setattr(settings, "forecast_data_source", "operational")
    monkeypatch.setattr(settings, "forecast_store_id", "SIM001")
    monkeypatch.setattr(settings, "assistant_provider", "ollama")
    monkeypatch.setattr(settings, "assistant_model", "test-model")
    monkeypatch.setattr(settings, "assistant_base_url", "http://127.0.0.1:11434/v1")
    first = client.post("/api/assistant/chat", json={"message": "Should I buy tomatoes?"})
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["recommendations"][0]["recommended_quantity"] == 4.5
    assert body["recommendations"][0]["source"] == "purchasing_optimizer"
    assert body["reply"] == "The optimizer recommends 4.5 kg of Tomato."
    assert "generate_purchase_recommendation" in body["tools_used"]
    assert "purchase_order" not in body["reply"].lower() or "not" in body["reply"].lower()
    second = client.post("/api/assistant/chat", json={"message": "Why that quantity?", "conversation_id": body["conversation_id"]})
    assert second.status_code == 200, second.text
    sent = calls[-1]
    assert any(message.get("content") == "Should I buy tomatoes?" for message in sent)


def test_disallowed_tool_cannot_change_records():
    db = _session()
    try:
        result = run_tool(db, "create_purchase_order", {"ingredient_name": "Tomato"})
    finally:
        db.close()
    assert result["ok"] is False
    assert "not allowed" in result["message"]


def test_provider_error_does_not_return_a_quantity(monkeypatch):
    def fail(messages, tools):
        from app.ai.errors import IntegrationError
        raise IntegrationError(503, "The language model could not be reached. No purchase quantity was calculated.")

    monkeypatch.setattr(agent, "complete", fail)
    monkeypatch.setattr(settings, "assistant_provider", "ollama")
    monkeypatch.setattr(settings, "assistant_model", "test-model")
    monkeypatch.setattr(settings, "assistant_base_url", "http://127.0.0.1:11434/v1")
    response = client.post("/api/assistant/chat", json={"message": "Buy tomatoes"})
    assert response.status_code == 503
    assert "No purchase quantity" in response.json()["detail"]

