from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.lot_schema import LotCreate, LotRead
from app.schemas.ai_schema import QualityEstimateRequest
from app.services.lot_service import LotService

router = APIRouter()

@router.get("", response_model=list[LotRead])
def list_lots(db: Session = Depends(get_db)):
    return LotService(db).list()

@router.get("/proches-expiration")
def close_to_expiry(db: Session = Depends(get_db)):
    return LotService(db).expiring_soon()

@router.get("/expires")
def expired_lots(db: Session = Depends(get_db)):
    return LotService(db).expired()

@router.get("/{lot_id}", response_model=LotRead)
def get_lot(lot_id: int, db: Session = Depends(get_db)):
    return LotService(db).get(lot_id)

@router.post("", response_model=LotRead)
def create_lot(payload: LotCreate, db: Session = Depends(get_db)):
    return LotService(db).create(payload)

@router.put("/{lot_id}", response_model=LotRead)
def update_lot(lot_id: int, payload: LotCreate, db: Session = Depends(get_db)):
    return LotService(db).update(lot_id, payload)

@router.delete("/{lot_id}")
def delete_lot(lot_id: int, db: Session = Depends(get_db)):
    LotService(db).delete(lot_id)
    return {"status": "deleted"}

@router.get("/{lot_id}/model-product")
def quality_model_product(lot_id: int, db: Session = Depends(get_db)):
    return LotService(db).quality_product(lot_id)

@router.post("/{lot_id}/estimate-quality")
def estimate_quality(lot_id: int, payload: QualityEstimateRequest, db: Session = Depends(get_db)):
    return LotService(db).estimate_quality(lot_id, payload)
