from __future__ import annotations
from sqlalchemy.orm import Session
from app.models.ingredient import Ingredient

class IngredientRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Ingredient).order_by(Ingredient.id).all()

    def get_by_id(self, ingredient_id: int):
        return self.db.query(Ingredient).filter(Ingredient.id == ingredient_id).first()

    def search_by_name(self, query: str):
        return self.db.query(Ingredient).filter(Ingredient.name.ilike(f"%{query}%")).all()

    def get_by_name_excluding_id(self, name: str, ingredient_id: int):
        return (
            self.db.query(Ingredient)
            .filter(Ingredient.name == name, Ingredient.id != ingredient_id)
            .first()
        )

    def create(self, **data):
        ingredient = Ingredient(**data)
        self.db.add(ingredient)
        self.db.commit()
        self.db.refresh(ingredient)
        return ingredient

    def update(self, ingredient: Ingredient, **data):
        for key, value in data.items():
            if value is not None:
                setattr(ingredient, key, value)
        self.db.commit()
        self.db.refresh(ingredient)
        return ingredient

    def delete(self, ingredient: Ingredient):
        self.db.delete(ingredient)
        self.db.commit()
