from __future__ import annotations
from sqlalchemy.orm import Session
from app.models.plat import Plat

class PlatRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Plat).order_by(Plat.id).all()

    def get_by_id(self, plat_id: int):
        return self.db.query(Plat).filter(Plat.id == plat_id).first()

    def create(self, **data):
        obj = Plat(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self, plat: Plat, **data):
        for key, value in data.items():
            if value is not None:
                setattr(plat, key, value)
        self.db.commit()
        self.db.refresh(plat)
        return plat

    def delete(self, plat: Plat):
        self.db.delete(plat)
        self.db.commit()
