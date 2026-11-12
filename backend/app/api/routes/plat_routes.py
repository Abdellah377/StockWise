from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.plat_schema import PlatCreate, PlatRead, PlatUpdate
from app.services.plat_service import PlatService

router = APIRouter()

@router.get("", response_model=list[PlatRead])
def list_plats(db: Session = Depends(get_db)):
    return PlatService(db).list()

@router.get("/{plat_id}", response_model=PlatRead)
def get_plat(plat_id: int, db: Session = Depends(get_db)):
    return PlatService(db).get(plat_id)

@router.post("", response_model=PlatRead)
def create_plat(payload: PlatCreate, db: Session = Depends(get_db)):
    return PlatService(db).create(payload)

@router.put("/{plat_id}", response_model=PlatRead)
def update_plat(plat_id: int, payload: PlatUpdate, db: Session = Depends(get_db)):
    return PlatService(db).update(plat_id, payload)

@router.delete("/{plat_id}")
def delete_plat(plat_id: int, db: Session = Depends(get_db)):
    PlatService(db).delete(plat_id)
    return {"status": "deleted"}
