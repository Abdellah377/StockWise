from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.recette_schema import RecipeCreate, RecipeDetailCreate, RecipeRead
from app.services.recette_service import RecetteService

router = APIRouter()

@router.get("", response_model=list[RecipeRead])
def list_recipes(db: Session = Depends(get_db)):
    return RecetteService(db).list()

@router.get("/{recipe_id}", response_model=RecipeRead)
def get_recipe(recipe_id: int, db: Session = Depends(get_db)):
    return RecetteService(db).get(recipe_id)

@router.post("", response_model=RecipeRead)
def create_recipe(payload: RecipeCreate, db: Session = Depends(get_db)):
    return RecetteService(db).create(payload)

@router.put("/{recipe_id}", response_model=RecipeRead)
def update_recipe(recipe_id: int, payload: RecipeCreate, db: Session = Depends(get_db)):
    return RecetteService(db).update(recipe_id, payload)

@router.delete("/{recipe_id}")
def delete_recipe(recipe_id: int, db: Session = Depends(get_db)):
    RecetteService(db).delete(recipe_id)
    return {"status": "deleted"}

@router.post("/{recipe_id}/ingredients")
def add_recipe_ingredient(recipe_id: int, payload: RecipeDetailCreate, db: Session = Depends(get_db)):
    return RecetteService(db).add_ingredient(recipe_id, payload)

@router.get("/{recipe_id}/ingredients")
def get_recipe_ingredients(recipe_id: int, db: Session = Depends(get_db)):
    return RecetteService(db).get_ingredients(recipe_id)
