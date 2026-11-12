from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from app.database import Base

class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=True)
    prediction_period = Column(String(50), nullable=False)
    predicted_quantity = Column(Float, default=0.0)
    unit_of_measure = Column(String(20), default="kg")
    prediction_date = Column(DateTime, default=datetime.utcnow)
    model_version = Column(String(80), nullable=True)
    status = Column(String(30), default="pending")
