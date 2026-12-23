"""Adapter for the V6 LSTM demand model.

There is exactly one demand model. The environment selects the history source;
this adapter only forwards an already validated request to the V6 bridge.
"""

from app.ai.interfaces.prediction_interface import PredictionInterface


class LSTMAdapter(PredictionInterface):
    def prepare_payload(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            return {"status": "not_available", "message": "Prediction service is not available yet."}
        return payload

    def request_prediction(self, *args, **kwargs):
        payload = args[0] if args else kwargs
        if not isinstance(payload, dict) or "ai_product_id" not in payload:
            return {"status": "not_available", "message": "Prediction service is not available yet."}
        source = payload.get("source")
        if source not in {"simulation", "operational"}:
            return {
                "status": "not_available",
                "message": "The V6 demand model needs an explicit simulation or operational source.",
            }
        request = {
            "product_id": payload["ai_product_id"],
            "source": source,
            "forecast_start_date": payload.get("forecast_start_date"),
            "closed_weekdays": payload.get("closed_weekdays"),
        }
        if source == "operational":
            request["store"] = payload.get("store")
            request["history"] = payload.get("history")

        from app.ai.runtime import predict_demand

        return predict_demand(request)
