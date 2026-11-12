from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ConsumptionCreate(BaseModel):
    ingredient_id: int
    plat_id: int | None = None
    service_id: int | None = None
    theoretical_quantity: float = 0.0
    real_quantity: float = 0.0
    unit_of_measure: str = "kg"
    period_start: datetime | None = None
    period_end: datetime | None = None


class ConsumptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    plat_id: int | None = None
    service_id: int | None = None
    theoretical_quantity: float
    real_quantity: float
    deviation: float
    unit_of_measure: str
    period_start: datetime
    period_end: datetime
