"""Read-only tools. Purchase quantities come from the existing optimizer."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.ai.errors import IntegrationError
from app.ai.integration import (
    HORIZON,
    estimate_quality,
    generate_forecast,
    recommend_for_manager,
    resolve_product_for_ingredient,
)
from app.ai.runtime import forecast_catalog
from app.ai.mapping import load_mappings, names_match
from app.core.configuration import settings
from app.models.lot import Lot
from app.repositories.ingredient_repository import IngredientRepository
from app.repositories.stock_repository import StockRepository
from app.schemas.ai_schema import ManagerPurchaseRequest, PredictionGenerateRequest, QualityEstimateRequest

MAX_SUMMARY_RUNS = 3
QUALITY_FIELDS = (
    "assessment_date",
    "supplier_reported_age_days",
    "freshness_score_1_to_5",
    "intake_temperature_c",
    "packaging_type",
)


def _day(value):
    if value is None:
        return None
    return value.date().isoformat() if hasattr(value, "date") else str(value)[:10]


def _error_text(exc: IntegrationError) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message") or detail)
    return str(detail)


def _find_ingredient(db, name: str):
    cleaned = str(name or "").strip()
    if not cleaned or len(cleaned) > 120:
        return None, {"ok": False, "message": "An ingredient name is required."}
    matches = [item for item in IngredientRepository(db).get_all() if names_match(item.name, cleaned)]
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        return None, {"ok": False, "message": f"More than one ingredient is named {cleaned!r}."}
    return None, {"ok": False, "message": f"No ingredient is named exactly {cleaned!r}."}


def _inventory_row(db, ingredient) -> dict:
    stock = StockRepository(db).get_by_ingredient_id(ingredient.id)
    quantity = float(stock.quantity) if stock is not None else None
    lots = db.query(Lot).filter(Lot.ingredient_id == ingredient.id).all()
    return {
        "ingredient_name": ingredient.name,
        "unit": ingredient.unit_of_measure,
        "aggregate_stock": quantity,
        "minimum_stock": float(ingredient.min_threshold or 0),
        "low_stock": quantity is not None and quantity <= float(ingredient.min_threshold or 0),
        "stock_recorded": stock is not None,
        "lots": [
            {
                "lot_id": lot.id,
                "quantity": float(lot.quantity or 0),
                "official_expiration": _day(lot.expiration_date),
                "estimated_quality_limit": _day(lot.estimated_limit_date),
                "supplier_name": lot.supplier,
            }
            for lot in lots[:5]
        ],
        "note": "Aggregate stock and lot quantities are separate. They were not added together.",
    }


def get_inventory(db, arguments: dict) -> dict:
    name = arguments.get("ingredient_name")
    if name:
        ingredient, error = _find_ingredient(db, name)
        if error:
            return error
        return {"ok": True, "record_type": "inventory", "ingredients": [_inventory_row(db, ingredient)]}
    rows = [_inventory_row(db, item) for item in IngredientRepository(db).get_all()]
    return {"ok": True, "record_type": "inventory", "ingredients": rows}


def get_demand_forecast(db, arguments: dict) -> dict:
    ingredient, error = _find_ingredient(db, arguments.get("ingredient_name"))
    if error:
        return error
    start = arguments.get("forecast_start_date")
    start = str(start)[:10] if start not in (None, "") else None
    product = resolve_product_for_ingredient(ingredient, forecast_catalog()["products"], load_mappings())
    if product is None:
        return {"ok": False, "message": "This ingredient is not yet supported by the forecasting model."}
    try:
        forecast = generate_forecast(
            db,
            PredictionGenerateRequest(
                ingredient_id=ingredient.id,
                ai_product_id=product["ai_product_id"],
                forecast_start_date=start,
                save=False,
            ),
        )
    except IntegrationError as exc:
        return {"ok": False, "message": _error_text(exc)}
    daily = forecast["forecast"]["daily_predictions"]
    provenance = forecast.get("provenance") or {}
    synthetic = bool(forecast.get("demo_data"))
    return {
        "ok": True,
        "record_type": "lstm_forecast",
        "ingredient_name": ingredient.name,
        "unit": ingredient.unit_of_measure,
        "forecast_start_date": daily[0]["date"],
        "daily_predictions": [{"date": row["date"], "quantity": row["quantity"]} for row in daily],
        "weekly_total": forecast["forecast"]["weekly_total"],
        "model_version": forecast["forecast"].get("model_version"),
        "data_provenance": provenance,
        "synthetic": synthetic,
        "saved": False,
        "note": (
            "This is a synthetic V6 simulation estimate. It is not operational "
            "consumption and it cannot be used for purchasing."
            if synthetic
            else "This is a V6 estimate from validated operational history. It is not a purchase quantity."
        ),
    }


def get_quality_life(db, arguments: dict) -> dict:
    lot = None
    if arguments.get("lot_id") not in (None, ""):
        try:
            lot_id = int(arguments["lot_id"])
        except (TypeError, ValueError):
            return {"ok": False, "message": "lot_id must be a whole number."}
        lot = db.query(Lot).filter(Lot.id == lot_id).first()
        if lot is None:
            return {"ok": False, "message": "That lot was not found."}
        ingredient = IngredientRepository(db).get_by_id(lot.ingredient_id)
    else:
        ingredient, error = _find_ingredient(db, arguments.get("ingredient_name"))
        if error:
            return error
        lots = db.query(Lot).filter(Lot.ingredient_id == ingredient.id).all()
        if len(lots) == 1:
            lot = lots[0]
        stored = [
            {
                "lot_id": item.id,
                "quantity": float(item.quantity or 0),
                "official_expiration": _day(item.expiration_date),
                "estimated_quality_limit": _day(item.estimated_limit_date),
            }
            for item in lots
        ]
        if not _assessment_complete(arguments) or len(lots) != 1:
            return {
                "ok": True,
                "record_type": "stored_quality",
                "ingredient_name": ingredient.name,
                "lots": stored,
                "new_estimate": None,
                "missing_features": [field for field in QUALITY_FIELDS if arguments.get(field) in (None, "")],
                "note": "Official expiration is separate from an estimated quality limit. A new estimate needs one lot and the assessment values. None were invented.",
            }
    missing = [field for field in QUALITY_FIELDS if arguments.get(field) in (None, "")]
    if missing:
        return {
            "ok": True,
            "record_type": "stored_quality",
            "ingredient_name": ingredient.name,
            "lot_id": None if lot is None else lot.id,
            "official_expiration": None if lot is None else _day(lot.expiration_date),
            "estimated_quality_limit": None if lot is None else _day(lot.estimated_limit_date),
            "missing_features": missing,
            "note": "A new quality-life estimate was not run because assessment values are missing.",
        }
    try:
        payload = QualityEstimateRequest(
            assessment_date=str(arguments["assessment_date"])[:10],
            supplier_reported_age_days=float(arguments["supplier_reported_age_days"]),
            freshness_score_1_to_5=int(arguments["freshness_score_1_to_5"]),
            intake_temperature_c=float(arguments["intake_temperature_c"]),
            packaging_type=str(arguments["packaging_type"]),
            save_on_lot=False,
        )
        estimate = estimate_quality(db, lot.id, payload)
    except (IntegrationError, ValueError) as exc:
        message = _error_text(exc) if isinstance(exc, IntegrationError) else str(exc)
        return {"ok": False, "message": message}
    return {
        "ok": True,
        "record_type": "xgboost_estimate",
        "ingredient_name": ingredient.name,
        "official_expiration": str(estimate["official_expiration_date"] or "")[:10] or None,
        "estimated_quality_limit": estimate["estimate"]["estimated_quality_limit_date"],
        "predicted_remaining_days": estimate["estimate"]["predicted_remaining_days"],
        "saved_on_lot": False,
        "note": "This is an estimated quality life, not a food-safety decision, and it did not change the official expiration.",
    }


def _assessment_complete(arguments: dict) -> bool:
    return all(arguments.get(field) not in (None, "") for field in QUALITY_FIELDS)


def _recommendation_card(result: dict) -> dict:
    return {
        "ingredient_name": result["ingredient_name"],
        "unit": result["unit"],
        "usable_stock": result["usable_stock"],
        "predicted_demand": result["predicted_demand"],
        "recommended_quantity": result["recommended_quantity"],
        "requested_delivery_date": result["requested_delivery_date"],
        "estimated_cost": result["estimated_cost"],
        "explanation": result["explanation"],
        "warnings": list(result.get("warnings") or []),
        "source": "purchasing_optimizer",
    }


def generate_purchase_recommendation(db, arguments: dict) -> dict:
    ingredient, error = _find_ingredient(db, arguments.get("ingredient_name"))
    if error:
        return error
    requested = arguments.get("requested_delivery_date")
    if requested in (None, ""):
        requested = datetime.now().date().isoformat()
        date_note = "No delivery date was requested. The quantity covers the current seven-day forecast, and the date shown is the first day of that week."
    else:
        requested = str(requested)[:10]
        date_note = "The requested delivery date is the day the manager wants the goods. The quantity is what to buy for the seven-day forecast. The forecast start was not changed."
    try:
        result = recommend_for_manager(
            db,
            ManagerPurchaseRequest(ingredient_id=ingredient.id, requested_delivery_date=requested),
        )
    except IntegrationError as exc:
        return {"ok": False, "message": _error_text(exc), "recommendation": None}
    card = _recommendation_card(result)
    return {
        "ok": True,
        "record_type": "optimizer_recommendation",
        "recommendation": card,
        "delivery_note": result["delivery_note"],
        "stock_note": result["stock_note"],
        "cost_note": result["cost_note"],
        "date_note": date_note,
        "purchase_order_created": False,
    }


def get_purchasing_summary(db, arguments: dict) -> dict:
    """Forecast only the shortest supported ingredients, at most three.

    A full pass would start one LSTM run per ingredient. The others are reported
    as not calculated.
    """
    del arguments
    if settings.forecast_data_source != "operational":
        return {
            "ok": False,
            "record_type": "optimizer_summary",
            "message": (
                "The application is running on the synthetic V6 demonstration dataset. "
                "Simulated demand cannot drive purchasing recommendations."
            ),
            "recommendations": [],
            "purchase_order_created": False,
        }
    today = datetime.now().date()
    products = forecast_catalog()["products"]
    mappings = load_mappings()
    candidates = []
    skipped = []
    for ingredient in IngredientRepository(db).get_all():
        stock = StockRepository(db).get_by_ingredient_id(ingredient.id)
        quantity = None if stock is None else float(stock.quantity)
        supported = resolve_product_for_ingredient(ingredient, products, mappings) is not None
        if not supported:
            skipped.append({"ingredient_name": ingredient.name, "reason": "This ingredient is not yet supported by the forecasting model."})
            continue
        if quantity is None:
            skipped.append({"ingredient_name": ingredient.name, "reason": "No aggregate stock record exists."})
            continue
        gap = quantity - float(ingredient.min_threshold or 0)
        candidates.append((gap, ingredient))
    candidates.sort(key=lambda item: item[0])
    chosen = candidates[:MAX_SUMMARY_RUNS]
    not_run = candidates[MAX_SUMMARY_RUNS:]
    recommendations = []
    for _gap, ingredient in chosen:
        outcome = generate_purchase_recommendation(
            db,
            {"ingredient_name": ingredient.name, "requested_delivery_date": today.isoformat()},
        )
        if outcome.get("ok") and outcome.get("recommendation"):
            recommendations.append(outcome["recommendation"])
        else:
            skipped.append({"ingredient_name": ingredient.name, "reason": outcome.get("message") or "The recommendation could not be calculated."})
    for _gap, ingredient in not_run:
        skipped.append({"ingredient_name": ingredient.name, "reason": "Not calculated in this request. Ask about this ingredient by name for its own recommendation."})
    return {
        "ok": True,
        "record_type": "optimizer_summary",
        "forecast_start_date": today.isoformat(),
        "forecast_end_date": (today + timedelta(days=HORIZON - 1)).isoformat(),
        "recommendations": recommendations,
        "not_calculated": skipped,
        "purchase_order_created": False,
        "note": "Only calculated rows are optimizer results. Missing rows were not filled with a quantity.",
    }


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_inventory",
            "description": "Read ingredient stock, units, minimums, and lots. Does not change stock.",
            "parameters": {
                "type": "object",
                "properties": {"ingredient_name": {"type": "string", "description": "Exact ingredient name. Omit to list all."}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_demand_forecast",
            "description": "Run the V6 LSTM for seven daily quantities. Simulation results are synthetic and cannot be used for purchasing. Does not recommend a purchase.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ingredient_name": {"type": "string"},
                    "forecast_start_date": {"type": "string", "description": "YYYY-MM-DD. Optional in the simulation environment; required for operational forecasts."},
                },
                "required": ["ingredient_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_quality_life",
            "description": "Read official expiration and any saved quality limit. A new estimate needs assessment values and does not overwrite the official date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ingredient_name": {"type": "string"},
                    "lot_id": {"type": "integer"},
                    "assessment_date": {"type": "string"},
                    "supplier_reported_age_days": {"type": "number"},
                    "freshness_score_1_to_5": {"type": "integer"},
                    "intake_temperature_c": {"type": "number"},
                    "packaging_type": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_purchase_recommendation",
            "description": "Ask the purchasing optimizer for one ingredient. This is the only source of a purchase quantity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ingredient_name": {"type": "string"},
                    "requested_delivery_date": {"type": "string", "description": "Requested arrival YYYY-MM-DD, not the forecast start."},
                },
                "required": ["ingredient_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_purchasing_summary",
            "description": "Ask the optimizer about the ingredients closest to their minimum. At most three forecasts are run.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

_DISPATCH = {
    "get_inventory": get_inventory,
    "get_demand_forecast": get_demand_forecast,
    "get_quality_life": get_quality_life,
    "generate_purchase_recommendation": generate_purchase_recommendation,
    "get_purchasing_summary": get_purchasing_summary,
}


def run_tool(db, name: str, arguments: dict) -> dict:
    function = _DISPATCH.get(name)
    if function is None:
        return {"ok": False, "message": "That action is not available. Purchase orders, stock changes, and sales changes are not allowed."}
    if not isinstance(arguments, dict):
        return {"ok": False, "message": "The tool arguments were not valid."}
    return function(db, arguments)
