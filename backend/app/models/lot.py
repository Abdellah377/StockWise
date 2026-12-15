from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.type_helpers import database_datetime, database_float

class Lot(Base):
    __tablename__ = "lots"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    quantity = Column(database_float(), default=0.0)
    received_date = Column(database_datetime(), default=datetime.utcnow)
    expiration_date = Column(database_datetime(), nullable=True)
    estimated_limit_date = Column(database_datetime(), nullable=True)
    status = Column(String(30), default="active")
    supplier = Column(String(150), nullable=True)

    ingredient = relationship("Ingredient", back_populates="lots")
