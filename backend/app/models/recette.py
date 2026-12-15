from __future__ import annotations
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.type_helpers import database_float

class Recipe(Base):
    __tablename__ = "recettes"

    id = Column(Integer, primary_key=True, index=True)
    plat_id = Column(Integer, ForeignKey("plats.id"), unique=True, nullable=False)
    name = Column(String(120), nullable=False, default="Recette")

    plat = relationship("Plat", back_populates="recipe")
    details = relationship("RecipeDetail", back_populates="recipe", cascade="all, delete-orphan")

class RecipeDetail(Base):
    __tablename__ = "details_recettes"

    id = Column(Integer, primary_key=True, index=True)
    recipe_id = Column(Integer, ForeignKey("recettes.id"), nullable=False)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    quantity_required = Column(database_float(), nullable=False)
    unit_of_measure = Column(String(20), nullable=False)

    recipe = relationship("Recipe", back_populates="details")
    ingredient = relationship("Ingredient", back_populates="recipe_details")
