from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StockCreate(BaseModel):
    ingredient_id: int
    quantity: float = 0.0


class StockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    quantity: float
    updated_at: datetime | None = None


class StockMovementCreate(BaseModel):
    ingredient_id: int
    movement_type: str
    quantity: float
    reason: str | None = None
    reference_type: str | None = None
    reference_id: int | None = None


class StockMovementIngredientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    ingredient: StockMovementIngredientRead
    movement_type: str
    quantity: float
    movement_date: datetime
    reason: str | None = None
    reference_type: str | None = None
    reference_id: int | None = None
