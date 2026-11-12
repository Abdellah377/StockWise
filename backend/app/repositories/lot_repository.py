from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models.lot import Lot

class LotRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Lot).order_by(Lot.received_date.desc()).all()

    def get_by_id(self, lot_id: int):
        return self.db.query(Lot).filter(Lot.id == lot_id).first()

    def create(self, **data):
        obj = Lot(**data)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self, lot: Lot, **data):
        for key, value in data.items():
            if value is not None:
                setattr(lot, key, value)
        self.db.commit()
        self.db.refresh(lot)
        return lot

    def delete(self, lot: Lot):
        self.db.delete(lot)
        self.db.commit()

    def expiring_soon(self, within_days: int = 7):
        now = datetime.utcnow()
        limit = now + timedelta(days=within_days)
        return (
            self.db.query(Lot)
            .filter(
                Lot.expiration_date.is_not(None),
                Lot.expiration_date >= now,
                Lot.expiration_date <= limit,
            )
            .order_by(Lot.expiration_date.asc())
            .all()
        )

    def expired(self):
        return self.db.query(Lot).filter(Lot.expiration_date.is_not(None), Lot.expiration_date < datetime.utcnow()).all()
