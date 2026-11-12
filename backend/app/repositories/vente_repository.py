from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.vente import Sale, SaleDetail

class VenteRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Sale).order_by(Sale.sale_date.desc()).all()

    def get_by_id(self, sale_id: int):
        return self.db.query(Sale).filter(Sale.id == sale_id).first()

    def create(self, **data):
        sale = Sale(**data)
        self.db.add(sale)
        self.db.commit()
        self.db.refresh(sale)
        return sale

    def add_detail(self, **data):
        detail = SaleDetail(**data)
        self.db.add(detail)
        self.db.commit()
        self.db.refresh(detail)
        return detail

    def update(self, sale: Sale, **data):
        for key, value in data.items():
            if value is not None:
                setattr(sale, key, value)
        self.db.commit()
        self.db.refresh(sale)
        return sale

    def get_by_period(self, start: datetime, end: datetime):
        return self.db.query(Sale).filter(Sale.sale_date >= start, Sale.sale_date <= end).all()

    def get_by_service(self, service_id: int):
        return self.db.query(Sale).filter(Sale.service_id == service_id).all()

    def get_by_plat(self, plat_id: int):
        return self.db.query(SaleDetail).filter(SaleDetail.plat_id == plat_id).all()

    def delete(self, sale: Sale):
        self.db.delete(sale)
        self.db.commit()
