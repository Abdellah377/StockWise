"""Typed tool arguments and JSON schemas for the assistant."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


def _valid_day(value: str) -> str:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError as exc:
        raise ValueError("Use a YYYY-MM-DD date.") from exc


class InventoryArgs(BaseModel):
    ingredient_name: str | None = Field(default=None, max_length=120, description="Exact ingredient name. Omit to list all ingredients.")


class LowStockArgs(BaseModel):
    pass


class ExpiringArgs(BaseModel):
    within_days: int = Field(default=7, ge=1, le=60, description="Look-ahead window in days.")
    ingredient_name: str | None = Field(default=None, max_length=120, description="Optional exact ingredient filter.")


class ForecastArgs(BaseModel):
    ingredient_name: str | None = Field(default=None, max_length=120, description="Exact ingredient name.")
    ingredient_names: list[str] | None = Field(default=None, max_length=41, description="Up to 41 exact ingredient names for a comparison.")
    forecast_start_date: str | None = Field(default=None, description="YYYY-MM-DD. Optional in simulation; required in operational mode.")

    @field_validator("forecast_start_date")
    @classmethod
    def day_is_valid(cls, value):
        return None if value in (None, "") else _valid_day(value)

    @field_validator("ingredient_names")
    @classmethod
    def names_are_bounded(cls, value):
        if value is None:
            return None
        cleaned = [name.strip() for name in value if isinstance(name, str) and name.strip()]
        if not cleaned:
            return None
        if len(cleaned) > 41:
            raise ValueError("At most 41 ingredient names can be compared.")
        if any(len(name) > 120 for name in cleaned):
            raise ValueError("Ingredient names must be 120 characters or fewer.")
        return cleaned


class ShortageArgs(BaseModel):
    forecast_start_date: str | None = Field(default=None, description="YYYY-MM-DD. Optional in simulation.")

    @field_validator("forecast_start_date")
    @classmethod
    def day_is_valid(cls, value):
        return None if value in (None, "") else _valid_day(value)


class RecommendationArgs(BaseModel):
    ingredient_name: str = Field(min_length=1, max_length=120, description="Exact ingredient name.")
    requested_delivery_date: str | None = Field(default=None, description="Requested arrival YYYY-MM-DD, not the forecast start.")
    safety_stock: float = Field(default=0.0, ge=0.0, le=100000.0, description="Extra stock in the ingredient unit.")

    @field_validator("requested_delivery_date")
    @classmethod
    def day_is_valid(cls, value):
        return None if value in (None, "") else _valid_day(value)


class PlanArgs(BaseModel):
    safety_stock: float = Field(default=0.0, ge=0.0, le=100000.0, description="Extra stock applied to every ingredient in its own unit.")
    ingredient_names: list[str] | None = Field(default=None, max_length=41, description="Optional subset of exact ingredient names.")

    @field_validator("ingredient_names")
    @classmethod
    def names_are_bounded(cls, value):
        if value is None:
            return None
        cleaned = [name.strip() for name in value if isinstance(name, str) and name.strip()]
        return cleaned or None


class QualityArgs(BaseModel):
    ingredient_name: str | None = Field(default=None, max_length=120)
    lot_id: int | None = Field(default=None, ge=1)
    assessment_date: str | None = None
    supplier_reported_age_days: float | None = Field(default=None, ge=0, le=3650)
    freshness_score_1_to_5: int | None = Field(default=None, ge=1, le=5)
    intake_temperature_c: float | None = Field(default=None, ge=-40, le=60)
    packaging_type: str | None = Field(default=None, max_length=60)


class SalesArgs(BaseModel):
    start_date: str | None = None
    end_date: str | None = None

    @field_validator("start_date", "end_date")
    @classmethod
    def day_is_valid(cls, value):
        return None if value in (None, "") else _valid_day(value)


class PopularDishesArgs(BaseModel):
    limit: int = Field(default=10, ge=1, le=50)


class ConsumptionArgs(BaseModel):
    ingredient_name: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=20, ge=1, le=100)


class RecipesArgs(BaseModel):
    dish_name: str | None = Field(default=None, max_length=120)


class DashboardArgs(BaseModel):
    pass


TOOL_SPECS = [
    ("get_inventory", "Read ingredient stock, units, minimums and lots. Read-only.", InventoryArgs),
    ("get_low_stock", "List ingredients at or below their minimum stock threshold, including missing stock records.", LowStockArgs),
    ("get_expiring_lots", "List lots already expired or expiring within a number of days. Official expiration only.", ExpiringArgs),
    ("get_demand_forecast", "Run V6 once for one or more ingredients and return seven daily demand estimates plus weekly totals. Simulation forecasts cannot drive operational purchasing.", ForecastArgs),
    ("get_shortage_analysis", "Compare seven-day V6 demand with usable stock and list ingredients that may run out.", ShortageArgs),
    ("get_quality_life", "Read official expiration and saved quality limits, or run XGBoost when all assessment values are supplied. Never changes the official date.", QualityArgs),
    ("generate_purchase_recommendation", "Ask the purchasing optimizer for one ingredient. The optimizer is the only source of a purchase quantity.", RecommendationArgs),
    ("get_purchasing_plan", "Calculate a complete seven-day purchasing plan. In simulation mode uses the isolated simulated inventory scenario and returns a simulation-labelled plan.", PlanArgs),
    ("get_sales_summary", "Aggregate sales totals by day over an optional date range.", SalesArgs),
    ("get_popular_dishes", "Rank dishes by quantity sold and revenue using recorded sales.", PopularDishesArgs),
    ("get_consumption_summary", "Summarise recorded real consumption by ingredient and unit.", ConsumptionArgs),
    ("get_recipes", "Read dishes and their recipe ingredients.", RecipesArgs),
    ("get_operations_dashboard", "Return a compact KPI summary of low stock, expiring lots and recorded consumption by unit.", DashboardArgs),
]
