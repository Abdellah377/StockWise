from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.ingredient_repository import IngredientRepository

class IngredientService:
    def __init__(self, db: Session):
        self.repo = IngredientRepository(db)

    def create(self, payload):
        if any(item.name.casefold() == payload.name.casefold() for item in self.repo.search_by_name(payload.name)):
            raise HTTPException(status_code=409, detail="Ingredient with same name already exists")
        if payload.unit_of_measure not in {"kg", "g", "L", "ml", "unit"}:
            raise HTTPException(status_code=400, detail="Unsupported unit of measure")
        return self.repo.create(**payload.model_dump())

    def get(self, ingredient_id: int):
        item = self.repo.get_by_id(ingredient_id)
        if not item:
            raise HTTPException(status_code=404, detail="Ingredient not found")
        return item

    def list(self):
        return self.repo.get_all()

    def update(self, ingredient_id: int, payload):
        ingredient = self.get(ingredient_id)
        if (
            payload.name is not None
            and self.repo.get_by_name_excluding_id(payload.name, ingredient_id)
        ):
            raise HTTPException(status_code=409, detail="Ingredient with same name already exists")
        return self.repo.update(ingredient, **payload.model_dump(exclude_unset=True))

    def delete(self, ingredient_id: int):
        ingredient = self.get(ingredient_id)
        self.repo.delete(ingredient)
        return True

    def search(self, name: str):
        return self.repo.search_by_name(name)
