from __future__ import annotations
from sqlalchemy.orm import Session
from app.models.prediction import Prediction

class PredictionRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, **data):
        obj = Prediction(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def get_all(self):
        return self.db.query(Prediction).order_by(Prediction.prediction_date.desc()).all()

    def get_by_id(self, prediction_id: int):
        return self.db.query(Prediction).filter(Prediction.id == prediction_id).first()

    def get_by_ingredient(self, ingredient_id: int):
        return self.db.query(Prediction).filter(Prediction.ingredient_id == ingredient_id).all()

    def get_by_service(self, service_id: int):
        return self.db.query(Prediction).filter(Prediction.service_id == service_id).all()
