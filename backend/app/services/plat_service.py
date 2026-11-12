from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.plat_repository import PlatRepository
from app.repositories.service_repository import ServiceRepository

class PlatService:
    def __init__(self, db: Session):
        self.repo = PlatRepository(db)
        self.service_repo = ServiceRepository(db)

    def create(self, payload):
        if not self.service_repo.get_by_id(payload.service_id):
            raise HTTPException(status_code=404, detail="Service not found")
        return self.repo.create(**payload.model_dump())

    def get(self, plat_id: int):
        item = self.repo.get_by_id(plat_id)
        if not item:
            raise HTTPException(status_code=404, detail="Plat not found")
        return item

    def list(self):
        return self.repo.get_all()

    def update(self, plat_id: int, payload):
        plat = self.get(plat_id)
        return self.repo.update(plat, **payload.model_dump(exclude_unset=True))

    def delete(self, plat_id: int):
        plat = self.get(plat_id)
        self.repo.delete(plat)
        return True

