from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LotCreate(BaseModel):
    ingredient_id: int
    quantity: float
    received_date: datetime | None = None
    expiration_date: datetime | None = None
    estimated_limit_date: datetime | None = None
    status: str = "active"
    supplier: str | None = None


class LotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    quantity: float
    received_date: datetime
    expiration_date: datetime | None = None
    estimated_limit_date: datetime | None = None
    status: str
    supplier: str | None = None
