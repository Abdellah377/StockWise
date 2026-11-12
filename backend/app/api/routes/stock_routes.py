from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.stock_schema import StockCreate, StockMovementRead, StockRead
from app.services.inventory_service import InventoryService

router = APIRouter()

@router.get("", response_model=list[StockRead])
def list_stocks(db: Session = Depends(get_db)):
    return InventoryService(db).list_stock()

@router.get("/mouvements", response_model=list[StockMovementRead])
def get_movements(db: Session = Depends(get_db)):
    return InventoryService(db).list_movements()

@router.get("/faibles")
def get_low_stock(db: Session = Depends(get_db)):
    return InventoryService(db).low_stock()

@router.get("/{ingredient_id}", response_model=StockRead)
def get_stock(ingredient_id: int, db: Session = Depends(get_db)):
    stock = InventoryService(db).stock_repo.get_by_ingredient_id(ingredient_id)
    if not stock:
        return {"id": 0, "ingredient_id": ingredient_id, "quantity": 0.0}
    return stock

@router.post("/entrees")
def add_stock_entry(payload: StockCreate, db: Session = Depends(get_db)):
    return InventoryService(db).add_stock(payload.ingredient_id, payload.quantity, "stock_entry")

@router.post("/sorties")
def add_stock_exit(payload: StockCreate, db: Session = Depends(get_db)):
    return InventoryService(db).remove_stock(payload.ingredient_id, payload.quantity, "stock_exit")
