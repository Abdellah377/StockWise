from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PredictionCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    ingredient_id: int
    service_id: int | None = None
    prediction_period: str
    predicted_quantity: float
    unit_of_measure: str = "kg"
    model_version: str | None = None
    status: str = "pending"


class PredictionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    ingredient_id: int
    service_id: int | None = None
    prediction_period: str
    predicted_quantity: float
    unit_of_measure: str
    prediction_date: datetime
    model_version: str | None = None
    status: str
