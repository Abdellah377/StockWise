from __future__ import annotations
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.vente_repository import VenteRepository
from app.repositories.plat_repository import PlatRepository
from app.repositories.service_repository import ServiceRepository

class VenteService:
    def __init__(self, db: Session):
        self.repo = VenteRepository(db)
        self.plat_repo = PlatRepository(db)
        self.service_repo = ServiceRepository(db)

    def create(self, payload):
        if not self.service_repo.get_by_id(payload.service_id):
            raise HTTPException(status_code=404, detail="Service not found")
        sale = self.repo.create(
            service_id=payload.service_id,
            sale_date=payload.sale_date or datetime.utcnow(),
            note=payload.note,
            total_amount=0.0,
        )
        total = 0.0
        for detail in payload.details:
            plat = self.plat_repo.get_by_id(detail.plat_id)
            if not plat:
                raise HTTPException(status_code=404, detail="Plat not found")
            total_detail = detail.quantity_sold * detail.unit_price
            self.repo.add_detail(
                sale_id=sale.id,
                plat_id=detail.plat_id,
                service_id=detail.service_id,
                quantity_sold=detail.quantity_sold,
                unit_price=detail.unit_price,
                total_amount=total_detail,
            )
            total += total_detail
        sale.total_amount = total
        self.repo.db.commit()
        self.repo.db.refresh(sale)
        return sale

    def get(self, sale_id: int):
        item = self.repo.get_by_id(sale_id)
        if not item:
            raise HTTPException(status_code=404, detail="Sale not found")
        return item

    def list(self):
        return self.repo.get_all()

    def update(self, sale_id: int, payload):
        sale = self.get(sale_id)
        return self.repo.update(sale, **payload.model_dump(exclude_unset=True))

    def cancel(self, sale_id: int):
        sale = self.get(sale_id)
        sale.note = (sale.note or "") + " | cancelled"
        self.repo.db.commit()
        return sale

    def get_by_period(self, start, end):
        return self.repo.get_by_period(start, end)

    def get_by_service(self, service_id: int):
        return self.repo.get_by_service(service_id)

    def get_by_plat(self, plat_id: int):
        return self.repo.get_by_plat(plat_id)

