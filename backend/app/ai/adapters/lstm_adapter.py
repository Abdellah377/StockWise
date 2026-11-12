from app.ai.interfaces.prediction_interface import PredictionInterface

class LSTMAdapter(PredictionInterface):
    def prepare_payload(self, ingredient_id, history, dates, service_id=None, available_quantity=None, horizon_days=7):
        return {
            "ingredient_id": ingredient_id,
            "history": history,
            "dates": dates,
            "service_id": service_id,
            "available_quantity": available_quantity,
            "horizon_days": horizon_days,
        }

    def request_prediction(self, *args, **kwargs):
        payload = args[0] if args else kwargs
        if not isinstance(payload, dict) or "ai_product_id" not in payload:
            return {"status": "not_available", "message": "Prediction service is not available yet."}
        from app.ai.runtime import predict_demand

        return predict_demand(
            {
                "product_id": payload["ai_product_id"],
                "history": payload["history"],
                "forecast_start_date": payload["forecast_start_date"],
                "closed_weekdays": payload.get("closed_weekdays"),
            }
        )
