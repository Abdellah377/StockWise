from __future__ import annotations
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.consommation_schema import ConsumptionCreate, ConsumptionRead
from app.services.consommation_service import ConsommationService

router = APIRouter()

@router.get("/theoriques")
def get_theoretical_consumptions(db: Session = Depends(get_db)):
    return ConsommationService(db).get_theoretical()

@router.get("/theoriques/vente/{sale_id}")
def theoretical_for_sale(sale_id: int, db: Session = Depends(get_db)):
    return ConsommationService(db).theoretical_for_sale(sale_id)

@router.get("/reelles")
def get_real_consumptions(db: Session = Depends(get_db)):
    return ConsommationService(db).get_real()

@router.post("/reelles", response_model=ConsumptionRead)
def record_real_consumption(payload: ConsumptionCreate, db: Session = Depends(get_db)):
    return ConsommationService(db).create_real_consumption(payload)

@router.get("/ecarts")
def get_consumption_gaps(db: Session = Depends(get_db)):
    return {"items": ConsommationService(db).get_real()}

@router.get("/ingredient/{ingredient_id}")
def get_by_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    return ConsommationService(db).get_by_ingredient(ingredient_id)

@router.get("/service/{service_id}")
def get_by_service(service_id: int, db: Session = Depends(get_db)):
    return ConsommationService(db).get_by_service(service_id)

@router.get("/periode")
def get_by_period(start: datetime = Query(...), end: datetime = Query(...), db: Session = Depends(get_db)):
    return ConsommationService(db).get_by_period(start, end)
