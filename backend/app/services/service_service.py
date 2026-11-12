from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.service_repository import ServiceRepository

class ServiceService:
    def __init__(self, db: Session):
        self.repo = ServiceRepository(db)

    def create(self, payload):
        return self.repo.create(**payload.model_dump())

    def get(self, service_id: int):
        item = self.repo.get_by_id(service_id)
        if not item:
            raise HTTPException(status_code=404, detail="Service not found")
        return item

    def list(self):
        return self.repo.get_all()

    def update(self, service_id: int, payload):
        service = self.get(service_id)
        return self.repo.update(service, **payload.model_dump(exclude_unset=True))

    def delete(self, service_id: int):
        service = self.get(service_id)
        self.repo.delete(service)
        return True

