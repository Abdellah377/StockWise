from __future__ import annotations
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.ingredient_schema import IngredientCreate, IngredientRead, IngredientUpdate
from app.services.ingredient_service import IngredientService

router = APIRouter()

@router.get("", response_model=list[IngredientRead])
def list_ingredients(db: Session = Depends(get_db)):
    return IngredientService(db).list()

@router.get("/search")
def search_ingredients(name: str = Query(...), db: Session = Depends(get_db)):
    return IngredientService(db).search(name)

@router.get("/{ingredient_id}", response_model=IngredientRead)
def get_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    return IngredientService(db).get(ingredient_id)

@router.post("", response_model=IngredientRead)
def create_ingredient(payload: IngredientCreate, db: Session = Depends(get_db)):
    return IngredientService(db).create(payload)

@router.put("/{ingredient_id}", response_model=IngredientRead)
def update_ingredient(ingredient_id: int, payload: IngredientUpdate, db: Session = Depends(get_db)):
    return IngredientService(db).update(ingredient_id, payload)

@router.delete("/{ingredient_id}")
def delete_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    IngredientService(db).delete(ingredient_id)
    return {"status": "deleted"}
