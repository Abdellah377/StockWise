from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.analytics_service import AnalyticsService

router = APIRouter()

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return AnalyticsService(db).dashboard()

@router.get("/consommation")
def consumption(db: Session = Depends(get_db)):
    return AnalyticsService(db).consumption_records()

@router.get("/consommation/services")
def consumption_services(db: Session = Depends(get_db)):
    return AnalyticsService(db).consumption_by_service()

@router.get("/consommation/ingredients")
def consumption_ingredients(db: Session = Depends(get_db)):
    return AnalyticsService(db).consumption_by_ingredient()

@router.get("/ecarts")
def gaps(db: Session = Depends(get_db)):
    return AnalyticsService(db).gaps()

@router.get("/stocks")
def stocks(db: Session = Depends(get_db)):
    return AnalyticsService(db).stock_summary()

@router.get("/alertes")
def alerts(db: Session = Depends(get_db)):
    return AnalyticsService(db).alerts()
