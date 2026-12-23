"""Trusted, validated message components.

Only these builders produce component payloads. The LLM never supplies numeric
values or executable UI. The frontend maps each trusted type to a React
component.
"""

from __future__ import annotations

import uuid


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _highest_day(daily):
    rows = [row for row in daily or [] if isinstance(row.get("quantity"), (int, float))]
    if not rows:
        return None
    return max(rows, key=lambda row: float(row["quantity"]))


def demand_forecast(item: dict, provenance: str = "operational") -> dict:
    daily = [
        {"date": row["date"], "quantity": float(row["quantity"])}
        for row in item.get("daily_predictions") or []
    ]
    highest = _highest_day(daily)
    return {
        "type": "demand_forecast",
        "id": _id("forecast"),
        "data": {
            "ingredient_name": item.get("ingredient_name") or item.get("product_name"),
            "unit": item.get("display_unit") or item.get("backend_unit") or item.get("unit"),
            "forecast_start_date": item.get("forecast_start_date"),
            "weekly_total": float(item.get("weekly_total") or 0.0),
            "daily_predictions": daily,
            "model_version": item.get("model_version") or "lstm-demand-v6-multi-core",
            "provenance": provenance,
            "highest_day": highest,
        },
    }


def demand_comparison(items: list[dict], provenance: str = "operational") -> dict:
    rows = []
    for item in items:
        daily = [
            {"date": row["date"], "quantity": float(row["quantity"])}
            for row in item.get("daily_predictions") or []
        ]
        rows.append(
            {
                "ingredient_name": item.get("ingredient_name") or item.get("product_name"),
                "unit": item.get("display_unit") or item.get("backend_unit") or item.get("unit"),
                "weekly_total": float(item.get("weekly_total") or 0.0),
                "highest_day": _highest_day(daily),
                "daily_predictions": daily,
            }
        )
    return {
        "type": "demand_comparison",
        "id": _id("comparison"),
        "data": {"items": rows, "provenance": provenance},
    }


def inventory_table(rows: list[dict], simulation: bool = False, title: str | None = None) -> dict:
    return {
        "type": "inventory_table",
        "id": _id("inventory"),
        "data": {"items": rows, "simulation": bool(simulation), "title": title},
    }


def stock_risk(rows: list[dict], simulation: bool) -> dict:
    return {
        "type": "stock_risk",
        "id": _id("risk"),
        "data": {"items": rows, "simulation": bool(simulation)},
    }


def purchasing_recommendation(item: dict, simulation: bool) -> dict:
    return {
        "type": "purchasing_recommendation",
        "id": _id("recommendation"),
        "data": {**item, "simulation": bool(simulation)},
    }


def purchasing_plan(
    items: list[dict],
    summary: dict,
    simulation: bool,
    forecast_start_date: str,
    delivery_date: str,
) -> dict:
    return {
        "type": "purchasing_plan",
        "id": _id("plan"),
        "data": {
            "items": items,
            "summary": summary,
            "simulation": bool(simulation),
            "forecast_start_date": forecast_start_date,
            "delivery_date": delivery_date,
        },
    }


def expiring_lots(rows: list[dict], within_days: int, simulation: bool = False) -> dict:
    return {
        "type": "expiring_lots",
        "id": _id("expiry"),
        "data": {"items": rows, "within_days": int(within_days), "simulation": bool(simulation)},
    }


def sales_trend(points: list[dict], total: float, currency: str = "MAD") -> dict:
    return {
        "type": "sales_trend",
        "id": _id("sales"),
        "data": {"points": points, "total": float(total), "currency": currency},
    }


def popular_dishes(items: list[dict]) -> dict:
    return {
        "type": "popular_dishes",
        "id": _id("dishes"),
        "data": {"items": items},
    }


def consumption_summary(items: list[dict]) -> dict:
    return {
        "type": "consumption_summary",
        "id": _id("consumption"),
        "data": {"items": items},
    }


def recipes(items: list[dict]) -> dict:
    return {
        "type": "recipes",
        "id": _id("recipes"),
        "data": {"items": items},
    }


def kpi_summary(items: list[dict], note: str | None = None) -> dict:
    return {
        "type": "kpi_summary",
        "id": _id("kpi"),
        "data": {"items": items, "note": note},
    }
