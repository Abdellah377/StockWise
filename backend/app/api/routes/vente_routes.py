from __future__ import annotations
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.vente_schema import SaleCreate, SaleRead
from app.services.vente_service import VenteService

router = APIRouter()

@router.get("", response_model=list[SaleRead])
def list_sales(db: Session = Depends(get_db)):
    return VenteService(db).list()

@router.get("/periode")
def get_sales_by_period(start: datetime = Query(...), end: datetime = Query(...), db: Session = Depends(get_db)):
    return VenteService(db).get_by_period(start, end)

@router.get("/service/{service_id}")
def get_sales_by_service(service_id: int, db: Session = Depends(get_db)):
    return VenteService(db).get_by_service(service_id)

@router.get("/{sale_id}", response_model=SaleRead)
def get_sale(sale_id: int, db: Session = Depends(get_db)):
    return VenteService(db).get(sale_id)

@router.post("", response_model=SaleRead)
def create_sale(payload: SaleCreate, db: Session = Depends(get_db)):
    return VenteService(db).create(payload)

@router.put("/{sale_id}", response_model=SaleRead)
def update_sale(sale_id: int, payload: SaleCreate, db: Session = Depends(get_db)):
    return VenteService(db).update(sale_id, payload)

@router.post("/{sale_id}/annulation")
def cancel_sale(sale_id: int, db: Session = Depends(get_db)):
    return VenteService(db).cancel(sale_id)
