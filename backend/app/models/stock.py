from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.type_helpers import database_datetime, database_float

class Stock(Base):
    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), unique=True, nullable=False)
    quantity = Column(database_float(), default=0.0, nullable=False)
    updated_at = Column(database_datetime(), default=datetime.utcnow, onupdate=datetime.utcnow)

    ingredient = relationship("Ingredient", back_populates="stocks")
    movements = relationship("StockMovement", back_populates="stock", cascade="all, delete-orphan")

class StockMovement(Base):
    __tablename__ = "mouvements_stock"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=True)
    movement_type = Column(String(20), nullable=False)
    quantity = Column(database_float(), nullable=False)
    movement_date = Column(database_datetime(), default=datetime.utcnow)
    reason = Column(String(200), nullable=True)
    reference_type = Column(String(50), nullable=True)
    reference_id = Column(Integer, nullable=True)

    ingredient = relationship("Ingredient", back_populates="movements")
    stock = relationship("Stock", back_populates="movements")
