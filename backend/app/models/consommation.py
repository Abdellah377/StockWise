from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, ForeignKey, Integer, String
from app.database import Base
from app.models.type_helpers import database_datetime, database_float

class Consumption(Base):
    __tablename__ = "consommations"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    plat_id = Column(Integer, ForeignKey("plats.id"), nullable=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=True)
    period_start = Column(database_datetime(), default=datetime.utcnow)
    period_end = Column(database_datetime(), default=datetime.utcnow)
    theoretical_quantity = Column(database_float(), default=0.0)
    real_quantity = Column(database_float(), default=0.0)
    deviation = Column(database_float(), default=0.0)
    unit_of_measure = Column(String(20), default="kg")
    created_at = Column(database_datetime(), default=datetime.utcnow)
