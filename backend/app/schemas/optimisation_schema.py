from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class OptimizationCreate(BaseModel):
    ingredient_id: int
    service_id: int | None = None
    period: str
    predicted_required_quantity: float = 0.0
    available_quantity: float = 0.0
    recommended_order_quantity: float = 0.0
    recommended_use_quantity: float = 0.0
    justification: str | None = None


class OptimizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    service_id: int | None = None
    period: str
    predicted_required_quantity: float
    available_quantity: float
    recommended_order_quantity: float
    recommended_use_quantity: float
    justification: str | None = None
