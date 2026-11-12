from app.ai.interfaces.optimizer_interface import OptimizerInterface

class OptimizerAdapter(OptimizerInterface):
    def prepare_payload(self, ingredient_id, predicted_quantity, available_quantity, min_threshold, recipe_requirements, lots, expiration_dates):
        return {
            "ingredient_id": ingredient_id,
            "predicted_quantity": predicted_quantity,
            "available_quantity": available_quantity,
            "min_threshold": min_threshold,
            "recipe_requirements": recipe_requirements,
            "lots": lots,
            "expiration_dates": expiration_dates,
        }

    def request_optimization(self, *args, **kwargs):
        payload = args[0] if args else kwargs
        if not isinstance(payload, dict) or "demand_forecast" not in payload:
            return {"status": "not_available", "message": "Optimizer service is not available yet."}
        from app.ai.runtime import run_optimizer

        return run_optimizer(
            payload["demand_forecast"],
            payload["inventory"],
            payload.get("incoming_deliveries") or [],
            payload.get("suppliers") or [],
            payload["config"],
        )
