from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.consommation import Consumption

class ConsommationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Consumption).order_by(Consumption.period_start.desc()).all()

    def create(self, **data):
        obj = Consumption(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def get_by_period(self, start: datetime, end: datetime):
        return self.db.query(Consumption).filter(Consumption.period_start >= start, Consumption.period_end <= end).all()

    def get_by_ingredient(self, ingredient_id: int):
        return self.db.query(Consumption).filter(Consumption.ingredient_id == ingredient_id).all()

    def get_by_service(self, service_id: int):
        return self.db.query(Consumption).filter(Consumption.service_id == service_id).all()
