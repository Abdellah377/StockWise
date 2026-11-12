from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.recette_repository import RecetteRepository
from app.repositories.plat_repository import PlatRepository
from app.repositories.ingredient_repository import IngredientRepository

class RecetteService:
    def __init__(self, db: Session):
        self.repo = RecetteRepository(db)
        self.plat_repo = PlatRepository(db)
        self.ingredient_repo = IngredientRepository(db)

    def create(self, payload):
        if not self.plat_repo.get_by_id(payload.plat_id):
            raise HTTPException(status_code=404, detail="Plat not found")
        recipe = self.repo.create(plat_id=payload.plat_id, name=payload.name)
        for detail in payload.details:
            if not self.ingredient_repo.get_by_id(detail.ingredient_id):
                raise HTTPException(status_code=404, detail="Ingredient not found")
            self.repo.add_detail(
                recipe_id=recipe.id,
                ingredient_id=detail.ingredient_id,
                quantity_required=detail.quantity_required,
                unit_of_measure=detail.unit_of_measure,
            )
        return recipe

    def get(self, recipe_id: int):
        item = self.repo.get_by_id(recipe_id)
        if not item:
            raise HTTPException(status_code=404, detail="Recipe not found")
        return item

    def list(self):
        return self.repo.get_all()

    def update(self, recipe_id: int, payload):
        recipe = self.get(recipe_id)
        if payload.name:
            recipe.name = payload.name
        self.repo.db.commit()
        return recipe

    def delete(self, recipe_id: int):
        recipe = self.get(recipe_id)
        self.repo.delete(recipe)
        return True

    def add_ingredient(self, recipe_id: int, detail_payload):
        recipe = self.get(recipe_id)
        if not self.ingredient_repo.get_by_id(detail_payload.ingredient_id):
            raise HTTPException(status_code=404, detail="Ingredient not found")
        return self.repo.add_detail(
            recipe_id=recipe.id,
            ingredient_id=detail_payload.ingredient_id,
            quantity_required=detail_payload.quantity_required,
            unit_of_measure=detail_payload.unit_of_measure,
        )

    def get_ingredients(self, recipe_id: int):
        recipe = self.get(recipe_id)
        return recipe.details

