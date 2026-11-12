from __future__ import annotations
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.lot_repository import LotRepository

class LotService:
    def __init__(self, db: Session):
        self.repo = LotRepository(db)

    def create(self, payload):
        if payload.quantity <= 0:
            raise HTTPException(status_code=400, detail="Lot quantity must be positive")
        return self.repo.create(**payload.model_dump())

    def get(self, lot_id: int):
        item = self.repo.get_by_id(lot_id)
        if not item:
            raise HTTPException(status_code=404, detail="Lot not found")
        return item

    def list(self):
        return self.repo.get_all()

    def update(self, lot_id: int, payload):
        lot = self.get(lot_id)
        return self.repo.update(lot, **payload.model_dump(exclude_unset=True))

    def delete(self, lot_id: int):
        lot = self.get(lot_id)
        self.repo.delete(lot)
        return True

    def expiring_soon(self):
        return self.repo.expiring_soon()

    def expired(self):
        return self.repo.expired()

    def calculate_shelf_life(self, received_date: datetime, expiration_date: datetime | None = None):
        if expiration_date is None:
            return None
        return (expiration_date - received_date).days

    def quality_product(self, lot_id: int):
        from app.ai.errors import IntegrationError
        from app.ai.integration import quality_product_for_lot
        from app.ai.mapping import UNSUPPORTED_QUALITY

        try:
            return quality_product_for_lot(self.repo.db, lot_id)
        except IntegrationError as exc:
            if exc.detail == UNSUPPORTED_QUALITY:
                return {"supported": False, "lot_id": lot_id, "message": exc.detail}
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    def estimate_quality(self, lot_id: int, payload):
        from app.ai.errors import IntegrationError
        from app.ai.integration import estimate_quality

        try:
            return estimate_quality(self.repo.db, lot_id, payload)
        except IntegrationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

