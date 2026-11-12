from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.optimisation_schema import OptimizationCreate, OptimizationRead
from app.schemas.ai_schema import ManagerPurchaseRequest, PurchaseGenerateRequest
from app.services.optimizer_service import OptimizerService

router = APIRouter()

@router.post("", response_model=OptimizationRead)
def create_optimization(payload: OptimizationCreate, db: Session = Depends(get_db)):
    return OptimizerService(db).create(payload)

@router.get("", response_model=list[OptimizationRead])
def list_optimizations(db: Session = Depends(get_db)):
    return OptimizerService(db).list()

@router.post("/generate")
def generate_optimization(payload: PurchaseGenerateRequest, db: Session = Depends(get_db)):
    return OptimizerService(db).generate(payload)

@router.post("/recommend")
def recommend_purchase(payload: ManagerPurchaseRequest, db: Session = Depends(get_db)):
    return OptimizerService(db).recommend(payload)

@router.get("/ingredient/{ingredient_id}")
def get_optimization_by_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    return OptimizerService(db).get_by_ingredient(ingredient_id)

@router.get("/{optimization_id}", response_model=OptimizationRead)
def get_optimization(optimization_id: int, db: Session = Depends(get_db)):
    return OptimizerService(db).get(optimization_id)
