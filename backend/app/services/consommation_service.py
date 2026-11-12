from __future__ import annotations
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.consommation_repository import ConsommationRepository
from app.repositories.recette_repository import RecetteRepository
from app.repositories.vente_repository import VenteRepository

class ConsommationService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ConsommationRepository(db)
        self.recipe_repo = RecetteRepository(db)
        self.sale_repo = VenteRepository(db)

    def calculate_theoretical(self, sale_id: int):
        sale = self.sale_repo.get_by_id(sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")
        totals = {}
        for detail in sale.details:
            recipe = self.recipe_repo.get_by_plat(detail.plat_id)
            if recipe is None:
                continue
            for comp in recipe.details:
                totals[comp.ingredient_id] = totals.get(comp.ingredient_id, 0.0) + (detail.quantity_sold * comp.quantity_required)
        return totals

    def create_real_consumption(self, payload):
        deviation = payload.real_quantity - payload.theoretical_quantity
        return self.repo.create(**payload.model_dump(), deviation=deviation)

    def get_real(self):
        return self.repo.get_all()

    def get_theoretical(self):
        return self.repo.get_all()

    def get_by_ingredient(self, ingredient_id: int):
        return self.repo.get_by_ingredient(ingredient_id)

    def get_by_service(self, service_id: int):
        return self.repo.get_by_service(service_id)

    def get_by_period(self, start: datetime, end: datetime):
        return self.repo.get_by_period(start, end)

    def theoretical_for_sale(self, sale_id: int):
        sale = self.sale_repo.get_by_id(sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")
        lines = []
        for detail in sale.details:
            recipe = self.recipe_repo.get_by_plat(detail.plat_id)
            if recipe is None:
                lines.append(
                    {
                        "plat_id": detail.plat_id,
                        "quantity_sold": detail.quantity_sold,
                        "ingredients": [],
                        "warning": "This dish has no recipe, so no theoretical ingredient use was calculated.",
                    }
                )
                continue
            ingredients = []
            for component in recipe.details:
                ingredient = component.ingredient
                ingredients.append(
                    {
                        "ingredient_id": component.ingredient_id,
                        "ingredient_name": ingredient.name if ingredient else None,
                        "recipe_quantity_per_dish": component.quantity_required,
                        "theoretical_quantity": detail.quantity_sold * component.quantity_required,
                        "unit_of_measure": component.unit_of_measure,
                    }
                )
            lines.append(
                {
                    "plat_id": detail.plat_id,
                    "quantity_sold": detail.quantity_sold,
                    "recipe_id": recipe.id,
                    "ingredients": ingredients,
                }
            )
        cancelled = "cancelled" in (sale.note or "").lower()
        return {
            "sale_id": sale.id,
            "cancelled": cancelled,
            "stock_impact": "none",
            "note": "Calculated from the sale and its recipes. Recording a sale does not reduce stock.",
            "warning": (
                "The sale note marks it as cancelled. The sale rows are still stored, and this calculation still includes them."
                if cancelled
                else None
            ),
            "lines": lines,
        }

    def calculate_gap(self, ingredient_id: int):
        rows = self.repo.get_by_ingredient(ingredient_id)
        if not rows:
            return 0.0
        return sum(item.real_quantity - item.theoretical_quantity for item in rows)

