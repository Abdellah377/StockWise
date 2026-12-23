"""Request bodies for model generation. These do not replace the saved-record schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PredictionGenerateRequest(BaseModel):
    ingredient_id: int
    ai_product_id: str | None = None
    # Optional for the simulation environment (defaults to the latest supported
    # origin). Required for operational V6 forecasts.
    forecast_start_date: str | None = None
    save: bool = False
    service_id: int | None = None


class MappingConfirmRequest(BaseModel):
    ingredient_id: int
    ai_product_id: str
    confirm_different_names: bool = False


class QualityEstimateRequest(BaseModel):
    ai_product_id: str | None = None
    assessment_date: str
    supplier_reported_age_days: float
    freshness_score_1_to_5: int
    intake_temperature_c: float
    packaging_type: str
    category: str | None = None
    save_on_lot: bool = True

    @field_validator("supplier_reported_age_days")
    @classmethod
    def age_is_not_negative(cls, value: float) -> float:
        if value < 0:
            raise ValueError("Supplier-reported age cannot be negative.")
        return value

    @field_validator("freshness_score_1_to_5")
    @classmethod
    def freshness_scale(cls, value: int) -> int:
        if value not in {1, 2, 3, 4, 5}:
            raise ValueError("Freshness score must be an integer from 1 to 5.")
        return value


class DailyQuantity(BaseModel):
    date: str
    quantity: float

    @field_validator("quantity")
    @classmethod
    def quantity_is_not_negative(cls, value: float) -> float:
        if value < 0:
            raise ValueError("Predicted quantity cannot be negative.")
        return value


class PurchaseSupplier(BaseModel):
    supplier_name: str
    unit_price: float
    lead_time_days: int
    unit: str | None = None

    @field_validator("unit_price")
    @classmethod
    def price_is_not_negative(cls, value: float) -> float:
        if value < 0:
            raise ValueError("Unit price cannot be negative.")
        return value

    @field_validator("lead_time_days")
    @classmethod
    def lead_time_is_not_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Lead time cannot be negative.")
        return value


class PurchaseDelivery(BaseModel):
    quantity: float
    expected_arrival_date: str
    status: str = "ordered"
    unit: str | None = None
    official_expiry_date: str | None = None

    @field_validator("quantity")
    @classmethod
    def quantity_is_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Incoming quantity must be positive.")
        return value


class ManagerPurchaseRequest(BaseModel):
    ingredient_id: int
    requested_delivery_date: str
    safety_stock: float | None = None

    @field_validator("safety_stock")
    @classmethod
    def extra_stock_is_not_negative(cls, value: float | None) -> float | None:
        if value is not None and value < 0:
            raise ValueError("Extra stock cannot be negative.")
        return value


class PurchaseGenerateRequest(BaseModel):
    ingredient_id: int
    ai_product_id: str
    planning_start_date: str
    daily_predictions: list[DailyQuantity] = Field(min_length=7, max_length=7)
    safety_stock: float = 0
    closed_weekdays: list[int | str] | None = None
    suppliers: list[PurchaseSupplier] = []
    incoming_deliveries: list[PurchaseDelivery] = []
    use_lot_quantities: bool = False
    save: bool = False
    service_id: int | None = None
    # Caller-declared provenance. Synthetic V6 forecasts are rejected before any
    # purchasing calculation or record is produced.
    forecast_provenance: Literal["operational", "simulation", "unknown"] = "unknown"

    @field_validator("safety_stock")
    @classmethod
    def safety_is_not_negative(cls, value: float) -> float:
        if value < 0:
            raise ValueError("Safety stock cannot be negative.")
        return value
