from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class PlatCreate(BaseModel):
    name: str
    description: str | None = None
    price: float = 0.0
    service_id: int
    is_available: bool = True


class PlatUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    price: float | None = None
    service_id: int | None = None
    is_available: bool | None = None


class PlatRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    price: float
    service_id: int
    is_available: bool
