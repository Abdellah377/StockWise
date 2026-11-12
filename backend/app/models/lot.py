from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base

class Lot(Base):
    __tablename__ = "lots"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    quantity = Column(Float, default=0.0)
    received_date = Column(DateTime, default=datetime.utcnow)
    expiration_date = Column(DateTime, nullable=True)
    estimated_limit_date = Column(DateTime, nullable=True)
    status = Column(String(30), default="active")
    supplier = Column(String(150), nullable=True)

    ingredient = relationship("Ingredient", back_populates="lots")
