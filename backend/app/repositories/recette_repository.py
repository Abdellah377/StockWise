from __future__ import annotations
from sqlalchemy.orm import Session
from app.models.recette import Recipe, RecipeDetail

class RecetteRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Recipe).order_by(Recipe.id).all()

    def get_by_id(self, recipe_id: int):
        return self.db.query(Recipe).filter(Recipe.id == recipe_id).first()

    def get_by_plat(self, plat_id: int):
        return self.db.query(Recipe).filter(Recipe.plat_id == plat_id).first()

    def create(self, **data):
        obj = Recipe(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def add_detail(self, **data):
        detail = RecipeDetail(**data)
        self.db.add(detail)
        self.db.commit()
        self.db.refresh(detail)
        return detail

    def get_ingredients_by_plat(self, plat_id: int):
        recipe = self.get_by_plat(plat_id)
        if recipe is None:
            return []
        return self.db.query(RecipeDetail).filter(RecipeDetail.recipe_id == recipe.id).all()

    def update_detail(self, recipe_detail: RecipeDetail, **data):
        for key, value in data.items():
            if value is not None:
                setattr(recipe_detail, key, value)
        self.db.commit()
        self.db.refresh(recipe_detail)
        return recipe_detail

    def delete(self, recipe: Recipe):
        self.db.delete(recipe)
        self.db.commit()

    def delete_detail(self, detail: RecipeDetail):
        self.db.delete(detail)
        self.db.commit()
