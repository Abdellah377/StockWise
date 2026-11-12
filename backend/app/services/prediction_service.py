from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.ai.adapters.lstm_adapter import LSTMAdapter
from app.repositories.prediction_repository import PredictionRepository

class PredictionService:
    def __init__(self, db: Session):
        self.repo = PredictionRepository(db)
        self.adapter = LSTMAdapter()

    def prepare_data(self, ingredient_id: int, history, dates, service_id=None, available_quantity=None, horizon_days=7):
        return self.adapter.prepare_payload(ingredient_id, history, dates, service_id, available_quantity, horizon_days)

    def request_prediction(self, ingredient_id: int, history, dates, service_id=None, available_quantity=None, horizon_days=7):
        payload = self.prepare_data(ingredient_id, history, dates, service_id, available_quantity, horizon_days)
        response = self.adapter.request_prediction(payload)
        if response.get("status") == "not_available":
            raise HTTPException(status_code=503, detail=response["message"])
        return response

    def create(self, payload):
        return self.repo.create(**payload.model_dump())

    def list(self):
        return self.repo.get_all()

    def get(self, prediction_id: int):
        item = self.repo.get_by_id(prediction_id)
        if not item:
            raise HTTPException(status_code=404, detail="Prediction not found")
        return item

    def get_by_ingredient(self, ingredient_id: int):
        return self.repo.get_by_ingredient(ingredient_id)

    def get_by_service(self, service_id: int):
        return self.repo.get_by_service(service_id)

    def model_product(self, ingredient_id: int):
        from fastapi import HTTPException
        from app.ai.errors import IntegrationError
        from app.ai.integration import model_product_for_ingredient
        from app.ai.mapping import UNSUPPORTED_FORECAST

        try:
            return model_product_for_ingredient(self.repo.db, ingredient_id)
        except IntegrationError as exc:
            if exc.detail == UNSUPPORTED_FORECAST:
                return {"supported": False, "message": exc.detail}
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    def generate(self, payload):
        from fastapi import HTTPException
        from app.ai.errors import IntegrationError
        from app.ai.integration import generate_forecast

        try:
            return generate_forecast(self.repo.db, payload)
        except IntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    @staticmethod
    def catalog():
        from fastapi import HTTPException
        from app.ai.errors import IntegrationError
        from app.ai.integration import catalog

        try:
            return catalog()
        except IntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    @staticmethod
    def mappings():
        from app.ai.mapping import load_mappings

        return {"mappings": load_mappings()}

    def confirm_mapping(self, payload):
        from fastapi import HTTPException
        from app.ai.errors import IntegrationError
        from app.ai.integration import confirm_mapping

        try:
            return confirm_mapping(self.repo.db, payload)
        except IntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    @staticmethod
    def training_report():
        from app.ai.integration import training_report

        return training_report()

