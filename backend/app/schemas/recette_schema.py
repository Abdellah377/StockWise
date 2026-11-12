from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class RecipeDetailCreate(BaseModel):
    ingredient_id: int
    quantity_required: float
    unit_of_measure: str


class RecipeCreate(BaseModel):
    plat_id: int
    name: str = "Recette"
    details: list[RecipeDetailCreate] = []


class RecipeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plat_id: int
    name: str


class RecipeDetailRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipe_id: int
    ingredient_id: int
    quantity_required: float
    unit_of_measure: str
