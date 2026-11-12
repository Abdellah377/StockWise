from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.ai.adapters.optimizer_adapter import OptimizerAdapter
from app.repositories.optimisation_repository import OptimisationRepository

class OptimizerService:
    def __init__(self, db: Session):
        self.repo = OptimisationRepository(db)
        self.adapter = OptimizerAdapter()

    def prepare_data(self, ingredient_id, predicted_quantity, available_quantity, min_threshold, recipe_requirements, lots, expiration_dates):
        return self.adapter.prepare_payload(ingredient_id, predicted_quantity, available_quantity, min_threshold, recipe_requirements, lots, expiration_dates)

    def request_optimization(self, ingredient_id, predicted_quantity, available_quantity, min_threshold, recipe_requirements, lots, expiration_dates):
        payload = self.prepare_data(ingredient_id, predicted_quantity, available_quantity, min_threshold, recipe_requirements, lots, expiration_dates)
        result = self.adapter.request_optimization(payload)
        if result.get("status") == "not_available":
            raise HTTPException(status_code=503, detail=result["message"])
        return result

    def create(self, payload):
        return self.repo.create(**payload.model_dump())

    def list(self):
        return self.repo.get_all()

    def get(self, optimization_id: int):
        item = self.repo.get_by_id(optimization_id)
        if not item:
            raise HTTPException(status_code=404, detail="Optimization result not found")
        return item

    def get_by_ingredient(self, ingredient_id: int):
        return self.repo.get_by_ingredient(ingredient_id)

    def recommend(self, payload):
        from app.ai.errors import IntegrationError
        from app.ai.integration import recommend_for_manager

        try:
            return recommend_for_manager(self.repo.db, payload)
        except IntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    def generate(self, payload):
        from app.ai.errors import IntegrationError
        from app.ai.integration import generate_purchase

        try:
            return generate_purchase(self.repo.db, payload)
        except IntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

