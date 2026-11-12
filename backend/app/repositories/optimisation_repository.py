from __future__ import annotations
from sqlalchemy.orm import Session
from app.models.resultat_optimisation import OptimizationResult

class OptimisationRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, **data):
        obj = OptimizationResult(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def get_all(self):
        return self.db.query(OptimizationResult).order_by(OptimizationResult.created_at.desc()).all()

    def get_by_id(self, optimization_id: int):
        return self.db.query(OptimizationResult).filter(OptimizationResult.id == optimization_id).first()

    def get_by_ingredient(self, ingredient_id: int):
        return self.db.query(OptimizationResult).filter(OptimizationResult.ingredient_id == ingredient_id).all()
