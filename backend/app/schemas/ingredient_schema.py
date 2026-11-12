from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IngredientCreate(BaseModel):
    name: str
    description: str | None = None
    category: str | None = None
    unit_of_measure: str = "kg"
    min_threshold: float = 0.0


class IngredientUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    unit_of_measure: str | None = None
    min_threshold: float | None = None


class IngredientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    category: str | None = None
    unit_of_measure: str
    min_threshold: float
    created_at: datetime
