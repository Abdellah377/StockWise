from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from app.database import Base

class Consumption(Base):
    __tablename__ = "consommations"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    plat_id = Column(Integer, ForeignKey("plats.id"), nullable=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=True)
    period_start = Column(DateTime, default=datetime.utcnow)
    period_end = Column(DateTime, default=datetime.utcnow)
    theoretical_quantity = Column(Float, default=0.0)
    real_quantity = Column(Float, default=0.0)
    deviation = Column(Float, default=0.0)
    unit_of_measure = Column(String(20), default="kg")
    created_at = Column(DateTime, default=datetime.utcnow)
