from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.type_helpers import database_datetime, database_float

class Sale(Base):
    __tablename__ = "ventes"

    id = Column(Integer, primary_key=True, index=True)
    sale_date = Column(database_datetime(), default=datetime.utcnow)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False)
    total_amount = Column(database_float(), default=0.0)
    note = Column(String(255), nullable=True)

    details = relationship("SaleDetail", back_populates="sale", cascade="all, delete-orphan")

class SaleDetail(Base):
    __tablename__ = "details_ventes"

    id = Column(Integer, primary_key=True, index=True)
    sale_id = Column(Integer, ForeignKey("ventes.id"), nullable=False)
    plat_id = Column(Integer, ForeignKey("plats.id"), nullable=False)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False)
    quantity_sold = Column(database_float(), nullable=False)
    unit_price = Column(database_float(), nullable=False)
    total_amount = Column(database_float(), nullable=False)

    sale = relationship("Sale", back_populates="details")
    plat = relationship("Plat", back_populates="sale_details")
