from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, ForeignKey, Integer, String
from app.database import Base
from app.models.type_helpers import database_datetime, database_float

class OptimizationResult(Base):
    __tablename__ = "resultats_optimisation"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=True)
    period = Column(String(50), nullable=False)
    predicted_required_quantity = Column(database_float(), default=0.0)
    available_quantity = Column(database_float(), default=0.0)
    recommended_order_quantity = Column(database_float(), default=0.0)
    recommended_use_quantity = Column(database_float(), default=0.0)
    justification = Column(String(255), nullable=True)
    created_at = Column(database_datetime(), default=datetime.utcnow)
