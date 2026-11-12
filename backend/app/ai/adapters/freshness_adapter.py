from app.ai.interfaces.freshness_interface import FreshnessInterface

class FreshnessAdapter(FreshnessInterface):
    def prepare_payload(self, ingredient_id, lot_quantity, received_date, expiration_date=None, estimated_limit_date=None):
        return {
            "ingredient_id": ingredient_id,
            "lot_quantity": lot_quantity,
            "received_date": received_date,
            "expiration_date": expiration_date,
            "estimated_limit_date": estimated_limit_date,
        }

    def estimate_shelf_life(self, *args, **kwargs):
        payload = args[0] if args else kwargs
        if not isinstance(payload, dict) or "product_id" not in payload and "PRODUCT_ID" not in payload:
            return {"status": "not_available", "message": "Freshness estimation service is not available yet."}
        from app.ai.runtime import predict_shelf_life

        return predict_shelf_life(payload)
