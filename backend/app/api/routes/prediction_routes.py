from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.prediction_schema import PredictionCreate, PredictionRead
from app.schemas.ai_schema import MappingConfirmRequest, PredictionGenerateRequest
from app.services.prediction_service import PredictionService

router = APIRouter()

@router.post("", response_model=PredictionRead)
def create_prediction(payload: PredictionCreate, db: Session = Depends(get_db)):
    return PredictionService(db).create(payload)

@router.get("", response_model=list[PredictionRead])
def list_predictions(db: Session = Depends(get_db)):
    return PredictionService(db).list()

@router.post("/generate")
def generate_prediction(payload: PredictionGenerateRequest, db: Session = Depends(get_db)):
    return PredictionService(db).generate(payload)

@router.get("/catalog")
def prediction_catalog():
    return PredictionService.catalog()

@router.get("/mappings")
def list_mappings():
    return PredictionService.mappings()

@router.post("/mappings")
def confirm_mapping(payload: MappingConfirmRequest, db: Session = Depends(get_db)):
    return PredictionService(db).confirm_mapping(payload)

@router.get("/training-report")
def training_report():
    return PredictionService.training_report()

@router.get("/model-product/{ingredient_id}")
def model_product_for_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    return PredictionService(db).model_product(ingredient_id)

@router.get("/ingredient/{ingredient_id}")
def get_predictions_for_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    return PredictionService(db).get_by_ingredient(ingredient_id)

@router.get("/service/{service_id}")
def get_predictions_for_service(service_id: int, db: Session = Depends(get_db)):
    return PredictionService(db).get_by_service(service_id)

@router.get("/{prediction_id}", response_model=PredictionRead)
def get_prediction(prediction_id: int, db: Session = Depends(get_db)):
    return PredictionService(db).get(prediction_id)
