from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SaleDetailCreate(BaseModel):
    plat_id: int
    service_id: int
    quantity_sold: float
    unit_price: float


class SaleCreate(BaseModel):
    service_id: int
    sale_date: datetime | None = None
    note: str | None = None
    details: list[SaleDetailCreate] = []


class SaleDetailRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plat_id: int
    quantity_sold: float
    unit_price: float
    total_amount: float


class SaleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sale_date: datetime
    service_id: int
    total_amount: float
    note: str | None = None
    details: list[SaleDetailRead] = []
