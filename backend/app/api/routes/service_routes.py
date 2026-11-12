from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.service_schema import ServiceCreate, ServiceRead, ServiceUpdate
from app.services.service_service import ServiceService

router = APIRouter()

@router.get("", response_model=list[ServiceRead])
def list_services(db: Session = Depends(get_db)):
    return ServiceService(db).list()

@router.get("/{service_id}", response_model=ServiceRead)
def get_service(service_id: int, db: Session = Depends(get_db)):
    return ServiceService(db).get(service_id)

@router.post("", response_model=ServiceRead)
def create_service(payload: ServiceCreate, db: Session = Depends(get_db)):
    return ServiceService(db).create(payload)

@router.put("/{service_id}", response_model=ServiceRead)
def update_service(service_id: int, payload: ServiceUpdate, db: Session = Depends(get_db)):
    return ServiceService(db).update(service_id, payload)

@router.delete("/{service_id}")
def delete_service(service_id: int, db: Session = Depends(get_db)):
    ServiceService(db).delete(service_id)
    return {"status": "deleted"}
