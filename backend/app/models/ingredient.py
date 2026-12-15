from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.type_helpers import database_datetime, database_float

class Ingredient(Base):
    __tablename__ = "ingredients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=True)
    category = Column(String(80), nullable=True)
    unit_of_measure = Column(String(20), nullable=False, default="kg")
    min_threshold = Column(database_float(), nullable=False, default=0.0)
    created_at = Column(database_datetime(), default=datetime.utcnow)

    stocks = relationship("Stock", back_populates="ingredient", cascade="all, delete-orphan")
    movements = relationship("StockMovement", back_populates="ingredient", cascade="all, delete-orphan")
    lots = relationship("Lot", back_populates="ingredient", cascade="all, delete-orphan")
    recipe_details = relationship("RecipeDetail", back_populates="ingredient", cascade="all, delete-orphan")
