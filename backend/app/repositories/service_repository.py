from __future__ import annotations
from sqlalchemy.orm import Session
from app.models.service import Service

class ServiceRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Service).order_by(Service.id).all()

    def get_by_id(self, service_id: int):
        return self.db.query(Service).filter(Service.id == service_id).first()

    def create(self, **data):
        obj = Service(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self, service: Service, **data):
        for key, value in data.items():
            if value is not None:
                setattr(service, key, value)
        self.db.commit()
        self.db.refresh(service)
        return service

    def delete(self, service: Service):
        self.db.delete(service)
        self.db.commit()
