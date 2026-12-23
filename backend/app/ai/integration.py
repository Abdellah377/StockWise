"""Translate backend records into the V6 demand model and optimizer inputs.

V6 is the only demand-forecasting model. The application environment selects
the history source:

* ``simulation`` - the synthetic SIM001 dataset. Forecasts are marked as
  synthetic and can never be saved as operational predictions or drive a
  purchase recommendation.
* ``operational`` - real restaurant observations. The adapter validates the
  configured V6 store identity, the complete daily consumption history for all
  required ingredients and the real customer counts. Missing observations raise
  explicit errors; nothing is padded, renamed or invented.
"""

from __future__ import annotations

import copy
import json
import math
from datetime import date, datetime, time, timedelta
from functools import lru_cache

from sqlalchemy import inspect, text

from app.ai.adapters.freshness_adapter import FreshnessAdapter
from app.ai.adapters.lstm_adapter import LSTMAdapter
from app.ai.adapters.optimizer_adapter import OptimizerAdapter
from app.ai.errors import IntegrationError
from app.ai.mapping import (
    UNSUPPORTED_FORECAST,
    UNSUPPORTED_QUALITY,
    load_mappings,
    names_match,
    quality_identity_products,
    resolve_identity,
    resolve_product_for_ingredient,
    units_compatible,
    write_mapping,
)
from app.ai.runtime import (
    INTEGRATED_ROOT,
    V6_MODEL_VERSION,
    forecast_catalog,
    predict_demand_batch,
    predict_shelf_life,
    shelf_catalog,
)
from app.core.configuration import settings
from app.models.consommation import Consumption
from app.models.ingredient import Ingredient
from app.models.lot import Lot
from app.repositories.ingredient_repository import IngredientRepository
from app.repositories.optimisation_repository import OptimisationRepository
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.stock_repository import StockRepository

HORIZON = 7
CUSTOMER_COUNT_TABLE = "customer_counts"
CUSTOMER_COUNT_COLUMNS = {"restaurant_id", "count_date", "customer_count"}


def catalog() -> dict:
    forecast_error = None
    shelf_error = None
    forecast = None
    shelf = None
    try:
        forecast = forecast_catalog()
    except IntegrationError as exc:
        forecast_error = exc.detail
    try:
        shelf = shelf_catalog()
    except IntegrationError as exc:
        shelf_error = exc.detail

    products = _merge_products(forecast, shelf)
    simulation = (forecast or {}).get("simulation")
    operational = dict((forecast or {}).get("operational") or {})
    operational.update(
        {
            "store_id": settings.forecast_store_id or None,
            "configured": bool(settings.forecast_store_id),
            "configured_store_supported": bool(
                settings.forecast_store_id
                and settings.forecast_store_id in set(operational.get("bundle_stores") or [])
            ),
        }
    )
    return {
        "products": products,
        "packaging_types": (shelf or {}).get("packaging_types", []),
        "closed_weekdays": (forecast or {}).get("closed_weekdays", []),
        "lookback": (forecast or {}).get("lookback"),
        "horizon": (forecast or {}).get("horizon", HORIZON),
        "forecast_data_source": settings.forecast_data_source,
        "simulation": simulation,
        "operational": operational,
        "fit_start": (forecast or {}).get("fit_start"),
        "fit_end": (forecast or {}).get("fit_end"),
        "lstm_model_version": (forecast or {}).get("model_version"),
        "shelf_model_version": (shelf or {}).get("model_version"),
        "historical_mean_baseline_saved": bool((shelf or {}).get("historical_mean_baseline_saved")),
        "unit_alias": {
            "backend_unit": "unit",
            "model_unit": "pieces",
            "quantity_converted": False,
        },
        "lstm_available": forecast is not None,
        "xgboost_available": shelf is not None,
        "errors": [item for item in (forecast_error, shelf_error) if item],
    }


def confirm_mapping(db, payload) -> dict:
    ingredient = _ingredient(db, payload.ingredient_id)
    product = _v6_product(payload.ai_product_id)
    shelf_product = _shelf_product(payload.ai_product_id, required=False)
    if shelf_product and shelf_product["name"] != product["name"]:
        raise IntegrationError(
            422,
            f"The demand model and the quality model disagree on the name of {payload.ai_product_id}.",
        )
    compatible, alias_note = units_compatible(ingredient.unit_of_measure, product["unit"])
    if not compatible:
        raise IntegrationError(
            422,
            (
                f"Unit mismatch. '{ingredient.name}' uses {ingredient.unit_of_measure!r}, "
                f"while {product['ai_product_id']} uses {product['unit']!r}."
            ),
        )
    if names_match(ingredient.name, product["name"]):
        return {
            "stored": False,
            "matched_by": "name_and_unit",
            "ingredient_id": ingredient.id,
            "ai_product_id": product["ai_product_id"],
            "unit_alias_note": alias_note,
            "message": "The ingredient name and unit already match this V6 product. No mapping entry was stored.",
        }
    if not payload.confirm_different_names:
        raise IntegrationError(
            422,
            (
                f"'{ingredient.name}' and '{product['name']}' are different names. "
                "Set confirm_different_names only after checking that they are the same ingredient."
            ),
        )
    entry = write_mapping(
        {
            "ingredient_id": ingredient.id,
            "ingredient_name": ingredient.name,
            "ai_product_id": product["ai_product_id"],
            "model_name": product["name"],
            "model_unit": product["unit"],
            "confirmed": True,
        }
    )
    return {"stored": True, "mapping": entry, "unit_alias_note": alias_note}


def model_product_for_ingredient(db, ingredient_id: int) -> dict:
    ingredient = _ingredient(db, ingredient_id)
    product = resolve_product_for_ingredient(ingredient, forecast_catalog()["products"], load_mappings())
    if product is None:
        raise IntegrationError(422, UNSUPPORTED_FORECAST)
    identity = resolve_identity(ingredient, product["ai_product_id"], product, load_mappings())
    return {"supported": True, **identity}


def generate_forecast(db, payload) -> dict:
    ingredient = _ingredient(db, payload.ingredient_id)
    _optional_service(db, payload.service_id)
    catalog_body = forecast_catalog()
    product_id = payload.ai_product_id
    if not product_id:
        product = resolve_product_for_ingredient(ingredient, catalog_body["products"], load_mappings())
        if product is None:
            raise IntegrationError(422, UNSUPPORTED_FORECAST)
        product_id = product["ai_product_id"]
    product = _v6_product(product_id, catalog_body["products"])
    identity = resolve_identity(ingredient, product_id, product, load_mappings())
    requested_start = payload.forecast_start_date

    if settings.forecast_data_source == "simulation":
        if payload.save:
            raise IntegrationError(
                422,
                {
                    "code": "simulation_not_savable",
                    "message": (
                        "The application is running on the synthetic V6 simulation dataset. "
                        "Those forecasts cannot be saved as operational predictions."
                    ),
                },
            )
        batch = simulation_batch(requested_start)
        result = _flatten_batch_item(batch, identity["ai_product_id"])
    else:
        if not requested_start:
            raise IntegrationError(422, "forecast_start_date is required for operational V6 forecasts.")
        start = _parse_day(requested_start, "forecast_start_date")
        origin = start - timedelta(days=1)
        store = _operational_store(catalog_body)
        history = operational_history(db, catalog_body, store, origin)
        request = {
            "ai_product_id": identity["ai_product_id"],
            "source": "operational",
            "forecast_start_date": start.isoformat(),
            "store": store,
            "history": history,
        }
        result = LSTMAdapter().request_prediction(request)

    _reject_placeholder(result)
    _validate_forecast(result, identity, requested_start)
    provenance = result.get("data_provenance") or {}
    demo_data = bool(result.get("demo_data")) or provenance.get("synthetic") is True

    saved_id = None
    if payload.save:
        if demo_data:
            raise IntegrationError(
                422,
                "A synthetic V6 forecast cannot be saved as an operational prediction.",
            )
        saved = PredictionRepository(db).create(
            ingredient_id=ingredient.id,
            service_id=payload.service_id,
            prediction_period=_period(result["forecast_start_date"], result["daily_predictions"]),
            predicted_quantity=result["weekly_total"],
            unit_of_measure=ingredient.unit_of_measure,
            model_version=result.get("model_version"),
            status="estimated",
        )
        saved_id = saved.id

    return {
        "estimated": True,
        "demo_data": demo_data,
        "history_source": provenance.get("source"),
        "provenance": provenance,
        "saved_prediction_id": saved_id,
        "saved_field": "predicted_quantity stores the seven-day total. The daily values are in this response.",
        "identity": identity,
        "forecast": result,
        "note": (
            "Synthetic V6 forecast from the SIM001 demonstration dataset. "
            "It cannot be saved or used for purchasing."
            if demo_data
            else "Estimated V6 forecast from validated operational history. "
            "This is not a recorded consumption and it does not change stock."
        ),
    }


@lru_cache(maxsize=4)
def _cached_simulation_batch(start_key: str) -> dict:
    batch = predict_demand_batch(
        {
            "source": "simulation",
            "forecast_start_date": None if start_key == "latest" else start_key,
        }
    )
    _validate_batch(batch)
    return batch


def simulation_batch(forecast_start_date: str | None = None) -> dict:
    """Return all 41 V6 simulation forecasts, reusing one cached inference."""
    catalog = forecast_catalog()
    bounds = catalog["simulation"]
    if not forecast_start_date:
        # Resolve the default once so every caller shares the same cache entry.
        forecast_start_date = bounds["last_forecast_start_date"]
    key = str(forecast_start_date)[:10]
    first = bounds["first_forecast_start_date"]
    last = bounds["last_forecast_start_date"]
    try:
        parsed = date.fromisoformat(key)
    except ValueError as exc:
        raise IntegrationError(
            422, f"Could not parse forecast_start_date: {forecast_start_date!r}. Use YYYY-MM-DD."
        ) from exc
    if not date.fromisoformat(first) <= parsed <= date.fromisoformat(last):
        raise IntegrationError(
            422,
            f"V6 simulation forecast start must be between {first} and {last}. "
            "Missing observations are never invented.",
        )
    return copy.deepcopy(_cached_simulation_batch(key))


def _flatten_batch_item(batch: dict, product_id: str) -> dict:
    item = next(
        (row for row in batch.get("products", []) if row.get("product_id") == product_id),
        None,
    )
    if item is None:
        raise IntegrationError(503, "V6 did not return the requested product. The result was discarded.")
    return {
        **item,
        "model_version": batch.get("model_version"),
        "restaurant_id": batch.get("restaurant_id"),
        "lookback": batch.get("lookback"),
        "horizon": batch.get("horizon"),
        "closed_weekdays": batch.get("closed_weekdays"),
        "demo_data": batch.get("demo_data"),
        "data_provenance": batch.get("data_provenance"),
    }


def _validate_batch(batch: dict) -> None:
    if batch.get("model_version") != V6_MODEL_VERSION:
        raise IntegrationError(503, "The demand model is not the V6 ensemble. The result was discarded.")
    products = batch.get("products")
    if not isinstance(products, list) or not products:
        raise IntegrationError(503, "V6 returned no products. The result was discarded.")
    if len(products) != len(forecast_catalog()["products"]):
        raise IntegrationError(503, "V6 did not return every supported product. The result was discarded.")
    seen = set()
    for item in products:
        product_id = item.get("product_id")
        if not product_id or product_id in seen:
            raise IntegrationError(503, "V6 returned a duplicate or missing product id. The result was discarded.")
        seen.add(product_id)
        daily = item.get("daily_predictions")
        if not isinstance(daily, list) or len(daily) != HORIZON:
            raise IntegrationError(503, "V6 did not return seven days for every product. The result was discarded.")
        days = [_parse_day(row.get("date"), "forecast date") for row in daily]
        if any(later - earlier != timedelta(days=1) for earlier, later in zip(days, days[1:])):
            raise IntegrationError(503, "V6 forecast dates are not consecutive. The result was discarded.")
        quantities = []
        for row in daily:
            value = row.get("quantity")
            if not isinstance(value, (int, float)) or not math.isfinite(float(value)) or float(value) < 0:
                raise IntegrationError(503, "V6 returned an invalid quantity. The result was discarded.")
            quantities.append(float(value))
        if abs(sum(quantities) - float(item.get("weekly_total") or 0.0)) > 0.002:
            raise IntegrationError(503, "A V6 weekly total is inconsistent. The result was discarded.")


def batch_forecasts(db, forecast_start_date: str | None = None) -> dict:
    """Return validated V6 forecasts for every supported product.

    Simulation uses one cached batch inference. Operational mode validates the
    complete real history once and runs one operational batch inference.
    """
    catalog_body = forecast_catalog()
    if settings.forecast_data_source == "simulation":
        batch = simulation_batch(forecast_start_date)
    else:
        if not forecast_start_date:
            raise IntegrationError(422, "forecast_start_date is required for operational V6 forecasts.")
        start = _parse_day(forecast_start_date, "forecast_start_date")
        store = _operational_store(catalog_body)
        history = operational_history(db, catalog_body, store, start - timedelta(days=1))
        batch = predict_demand_batch(
            {
                "source": "operational",
                "forecast_start_date": start.isoformat(),
                "store": store,
                "history": history,
            }
        )
        _validate_batch(batch)

    ingredients = db.query(Ingredient).all()
    by_name = {item.name.strip().casefold(): item for item in ingredients}
    for item in batch["products"]:
        item["model_version"] = batch.get("model_version")
        ingredient = by_name.get(str(item.get("product_name") or "").strip().casefold())
        item["ingredient_id"] = ingredient.id if ingredient is not None else None
        item["database_name"] = ingredient.name if ingredient is not None else None
        item["backend_unit"] = (
            ingredient.unit_of_measure
            if ingredient is not None
            else ("unit" if item.get("unit") == "pieces" else item.get("unit"))
        )
        item["minimum_stock"] = float(ingredient.min_threshold or 0) if ingredient is not None else None
    batch["synthetic"] = bool(batch.get("demo_data"))
    return batch


def _quality_products() -> list[dict]:
    return quality_identity_products(forecast_catalog()["products"], shelf_catalog()["products"])


def quality_product_for_lot(db, lot_id: int) -> dict:
    lot = db.query(Lot).filter(Lot.id == lot_id).first()
    if lot is None:
        raise IntegrationError(404, "Lot not found")
    ingredient = _ingredient(db, lot.ingredient_id)
    product = resolve_product_for_ingredient(ingredient, _quality_products(), load_mappings())
    if product is None:
        raise IntegrationError(422, UNSUPPORTED_QUALITY)
    identity = resolve_identity(ingredient, product["ai_product_id"], product, load_mappings())
    return {"supported": True, "lot_id": lot.id, **identity}


def estimate_quality(db, lot_id: int, payload) -> dict:
    lot = db.query(Lot).filter(Lot.id == lot_id).first()
    if lot is None:
        raise IntegrationError(404, "Lot not found")
    ingredient = _ingredient(db, lot.ingredient_id)
    shelf = shelf_catalog()
    if not shelf.get("historical_mean_baseline_saved"):
        baseline_note = (
            "No per-product historical-mean baseline is stored with the model. "
            "Long-life categories do not receive a fallback estimate."
        )
    else:
        baseline_note = "A historical-mean baseline is present in the model artifact."

    product_id = str(payload.ai_product_id).strip() if payload.ai_product_id else ""
    if not product_id:
        product = resolve_product_for_ingredient(ingredient, _quality_products(), load_mappings())
        if product is None:
            raise IntegrationError(422, UNSUPPORTED_QUALITY)
        product_id = product["ai_product_id"]
    products = {item["ai_product_id"]: item for item in shelf["products"]}
    shelf_product = products.get(product_id)
    if shelf_product is None:
        raise IntegrationError(422, f"Unknown model product id {product_id!r}.")
    demand_product = _v6_product(product_id)
    if shelf_product["name"] != demand_product["name"]:
        raise IntegrationError(422, "The demand model and the quality model do not agree on this product name.")
    catalog_product = {
        "ai_product_id": shelf_product["ai_product_id"],
        "name": shelf_product["name"],
        "unit": demand_product["unit"],
        "category": shelf_product["category"],
    }
    identity = resolve_identity(ingredient, product_id, catalog_product, load_mappings())
    packaging = str(payload.packaging_type).strip()
    if packaging not in set(shelf.get("packaging_types") or []):
        known = ", ".join(shelf.get("packaging_types") or [])
        raise IntegrationError(422, f"Unknown packaging type {packaging!r}. Known values: {known}.")

    features = {
        "product_id": identity["ai_product_id"],
        "assessment_date": payload.assessment_date,
        "supplier_reported_age_days": payload.supplier_reported_age_days,
        "freshness_score_1_to_5": payload.freshness_score_1_to_5,
        "intake_temperature_c": payload.intake_temperature_c,
        "packaging_type": packaging,
    }
    if payload.category:
        features["category"] = payload.category
    result = FreshnessAdapter().estimate_shelf_life(features)
    _reject_placeholder(result)

    if payload.save_on_lot:
        lot.estimated_limit_date = datetime.strptime(result["estimated_quality_limit_date"], "%Y-%m-%d")
        db.commit()
        db.refresh(lot)

    official = lot.expiration_date.isoformat() if lot.expiration_date else None
    return {
        "estimated": True,
        "lot_id": lot.id,
        "identity": identity,
        "official_expiration_date": official,
        "estimate": result,
        "saved_on_lot": bool(payload.save_on_lot),
        "saved_field": "estimated_limit_date" if payload.save_on_lot else None,
        "baseline_note": baseline_note,
        "note": "The official expiration date was not changed.",
    }


def assess_requested_delivery(forecast_start, requested) -> dict:
    """Compare a requested arrival with the seven-day forecast window.

    The forecast start stays the first day of that window. The requested date
    is not copied over it.
    """
    last = forecast_start + timedelta(days=HORIZON - 1)
    inside = forecast_start <= requested <= last
    if inside:
        message = (
            f"The quantity covers predicted use from {forecast_start.isoformat()} to {last.isoformat()}. "
            f"The requested delivery date is {requested.isoformat()}. "
            "That date was not used as the forecast start."
        )
    else:
        message = (
            f"The purchasing model only covers seven days, from {forecast_start.isoformat()} to {last.isoformat()}. "
            f"{requested.isoformat()} is outside that forecast. It was not used as the forecast start, "
            "and no purchase was calculated for it."
        )
    return {
        "inside_horizon": inside,
        "forecast_start": forecast_start.isoformat(),
        "forecast_end": last.isoformat(),
        "requested_delivery_date": requested.isoformat(),
        "message": message,
    }


def lots_hold_usable_stock(lots) -> bool:
    """Use lot quantities when any lot has stock. The aggregate balance is not added."""
    return any(float(lot.quantity or 0) > 0 for lot in lots)


def recommend_for_manager(db, payload) -> dict:
    from app.schemas.ai_schema import PredictionGenerateRequest, PurchaseGenerateRequest

    if settings.forecast_data_source != "operational":
        raise IntegrationError(
            422,
            {
                "code": "simulation_not_purchasable",
                "message": (
                    "The application is running on the synthetic V6 demonstration dataset. "
                    "Simulated demand cannot drive a purchasing recommendation or any "
                    "operational write. Configure real V6 history and "
                    "FORECAST_DATA_SOURCE=operational to use purchasing."
                ),
            },
        )
    ingredient = _ingredient(db, payload.ingredient_id)
    product = resolve_product_for_ingredient(ingredient, forecast_catalog()["products"], load_mappings())
    if product is None:
        raise IntegrationError(422, UNSUPPORTED_FORECAST)
    forecast_start = datetime.now().date()
    requested = _parse_day(payload.requested_delivery_date, "requested_delivery_date")
    delivery = assess_requested_delivery(forecast_start, requested)
    if not delivery["inside_horizon"]:
        raise IntegrationError(422, delivery["message"])

    forecast = generate_forecast(
        db,
        PredictionGenerateRequest(
            ingredient_id=ingredient.id,
            ai_product_id=product["ai_product_id"],
            forecast_start_date=forecast_start.isoformat(),
            save=False,
        ),
    )
    daily = forecast["forecast"]["daily_predictions"]
    if [row["date"] for row in daily] != [
        (forecast_start + timedelta(days=offset)).isoformat() for offset in range(HORIZON)
    ]:
        raise IntegrationError(503, "The forecast dates do not match the seven-day planning window. The recommendation was discarded.")

    lots = db.query(Lot).filter(Lot.ingredient_id == ingredient.id).all()
    use_lots = lots_hold_usable_stock(lots)
    extra_stock = 0.0 if payload.safety_stock is None else float(payload.safety_stock)
    purchase = generate_purchase(
        db,
        PurchaseGenerateRequest(
            ingredient_id=ingredient.id,
            ai_product_id=product["ai_product_id"],
            planning_start_date=forecast_start.isoformat(),
            daily_predictions=[{"date": row["date"], "quantity": row["quantity"]} for row in daily],
            safety_stock=extra_stock,
            closed_weekdays=[],
            suppliers=[],
            incoming_deliveries=[],
            use_lot_quantities=use_lots,
            save=False,
            forecast_provenance="operational",
        ),
    )
    result = purchase["recommendation_result"]
    recommendation = result["recommendation"]
    identity = purchase["identity"]
    display_unit = identity["backend_unit"]
    warnings = []
    for warning in result.get("warnings") or []:
        text_value = str(warning)
        lowered = text_value.lower()
        if "not added together" in lowered or "not a purchase order" in lowered or "selected source" in lowered or "was not added" in lowered:
            continue
        if "supplier" in lowered:
            continue
        warnings.append(text_value)
    if purchase["stock_source"] == "lots":
        stock_note = (
            "Usable stock is the lot quantity. The aggregate balance was not added, so stock was not counted twice."
        )
    else:
        stock_note = "No lot quantity is recorded, so usable stock is the aggregate balance."
    if abs(purchase["aggregate_stock_quantity"] - purchase["lot_quantity_total"]) > 1e-6:
        stock_note += " The two records differ; only one was used."
    demand_text = result["weekly_predicted_demand"]
    stock_text = result["usable_inventory"]
    buy_quantity = recommendation["quantity"]
    if buy_quantity and float(buy_quantity) > 0:
        explanation = (
            f"Predicted use for {ingredient.name} is {demand_text} {display_unit}. "
            f"Usable stock is {stock_text} {display_unit}. "
            f"Buy {buy_quantity} {display_unit} to cover the use that stock does not cover."
        )
        if extra_stock > 0:
            explanation += f" This includes {extra_stock} {display_unit} of extra stock."
    else:
        explanation = (
            f"No purchase is needed for {ingredient.name}. "
            f"Predicted use is {demand_text} {display_unit} and usable stock is {stock_text} {display_unit}."
        )
    return {
        "ingredient_name": ingredient.name,
        "unit": display_unit,
        "recommended_quantity": recommendation["quantity"],
        "requested_delivery_date": requested.isoformat(),
        "delivery_note": delivery["message"],
        "forecast_start_date": delivery["forecast_start"],
        "forecast_end_date": delivery["forecast_end"],
        "predicted_demand": result["weekly_predicted_demand"],
        "daily_demand": [
            {"date": row["date"], "quantity": row["demand"], "shortage": row["shortage"]}
            for row in result["daily_projection"]
        ],
        "usable_stock": result["usable_inventory"],
        "stock_note": stock_note,
        "estimated_cost": None,
        "cost_note": "No price is recorded, so no cost was calculated.",
        "extra_stock": extra_stock,
        "explanation": explanation,
        "warnings": warnings,
        "purchase_order_created": False,
        "data_provenance": {"source": "operational", "synthetic": False},
        "note": "This is a quantity recommendation, not a purchase order. The forecast starts on the current seven-day window, not on the requested delivery date.",
    }


def generate_purchase(db, payload) -> dict:
    ingredient = _ingredient(db, payload.ingredient_id)
    _optional_service(db, payload.service_id)
    provenance = getattr(payload, "forecast_provenance", "unknown")
    if provenance == "simulation":
        raise IntegrationError(
            422,
            {
                "code": "simulation_not_purchasable",
                "message": (
                    "The supplied daily predictions come from the synthetic V6 "
                    "simulation dataset. They cannot be turned into a purchasing "
                    "record or recommendation."
                ),
            },
        )
    product = _v6_product(payload.ai_product_id)
    identity = resolve_identity(ingredient, payload.ai_product_id, product, load_mappings())
    start = _parse_day(payload.planning_start_date, "planning_start_date")
    expected = [(start + timedelta(days=offset)).isoformat() for offset in range(HORIZON)]
    supplied = {item.date[:10]: item.quantity for item in payload.daily_predictions}
    if list(supplied) != expected and set(supplied) != set(expected):
        raise IntegrationError(
            422,
            "daily_predictions must be the seven consecutive dates that start on planning_start_date. Missing days are not filled.",
        )
    if any(day not in supplied for day in expected):
        raise IntegrationError(422, "One or more planning days have no predicted quantity. Missing days are not filled with zero.")

    category = None
    try:
        shelf_product = _shelf_product(identity["ai_product_id"], required=False)
        if shelf_product:
            category = shelf_product["category"]
    except IntegrationError:
        category = None

    demand = {
        "product_id": identity["ai_product_id"],
        "product_name": identity["model_name"],
        "unit": identity["model_unit"],
        "category": category,
        "daily_predictions": [{"date": day, "quantity": supplied[day]} for day in expected],
    }
    stock = StockRepository(db).get_by_ingredient_id(ingredient.id)
    aggregate_quantity = float(stock.quantity) if stock is not None else 0.0
    lots = db.query(Lot).filter(Lot.ingredient_id == ingredient.id).all()
    lot_total = float(sum(lot.quantity or 0 for lot in lots))
    extra_warnings = [
        "Lot quantities and the aggregate stock balance were not added together.",
        "This recommendation is not a purchase order.",
    ]
    if payload.use_lot_quantities:
        batches = []
        for lot in lots:
            if lot.quantity is None or lot.quantity <= 0:
                continue
            batch = {
                "quantity": float(lot.quantity),
                "official_expiry_date": lot.expiration_date.date().isoformat() if lot.expiration_date else None,
            }
            if lot.estimated_limit_date is not None:
                batch["predicted_quality_limit_date"] = lot.estimated_limit_date.date().isoformat()
                batch["estimate_source"] = "xgboost"
            batches.append(batch)
        inventory = {
            "product_id": identity["ai_product_id"],
            "unit": identity["model_unit"],
            "batches": batches,
        }
        stock_source = "lots"
        extra_warnings.append("Usable stock was taken from lot quantities. The aggregate stock balance was not added.")
    else:
        inventory = {
            "product_id": identity["ai_product_id"],
            "unit": identity["model_unit"],
            "quantity": aggregate_quantity,
        }
        stock_source = "aggregate_stock"
        extra_warnings.append("Usable stock is the aggregate balance. Individual lot quantities were not added.")
    if abs(aggregate_quantity - lot_total) > 1e-6:
        extra_warnings.append(
            "The aggregate stock balance and the sum of lot quantities differ. Only the selected source was used."
        )

    suppliers = []
    for supplier in payload.suppliers:
        _reject_foreign_unit(supplier.unit, identity, "Supplier")
        suppliers.append(
            {
                "supplier_name": supplier.supplier_name,
                "product_id": identity["ai_product_id"],
                "unit": identity["model_unit"],
                "unit_price": supplier.unit_price,
                "lead_time_days": supplier.lead_time_days,
            }
        )
    deliveries = []
    for delivery in payload.incoming_deliveries:
        _reject_foreign_unit(delivery.unit, identity, "Delivery")
        deliveries.append(
            {
                "product_id": identity["ai_product_id"],
                "unit": identity["model_unit"],
                "quantity": delivery.quantity,
                "expected_arrival_date": delivery.expected_arrival_date,
                "status": delivery.status,
                "official_expiry_date": delivery.official_expiry_date,
            }
        )

    result = OptimizerAdapter().request_optimization(
        {
            "demand_forecast": demand,
            "inventory": inventory,
            "incoming_deliveries": deliveries,
            "suppliers": suppliers,
            "config": {
                "planning_start_date": start.isoformat(),
                "horizon_days": HORIZON,
                "safety_stock": payload.safety_stock,
                "closed_weekdays": payload.closed_weekdays or [],
            },
        }
    )
    _reject_placeholder(result)
    result = dict(result)
    result["warnings"] = list(result.get("warnings") or []) + extra_warnings

    saved_id = None
    if payload.save:
        explanation = result.get("explanation") or ""
        saved = OptimisationRepository(db).create(
            ingredient_id=ingredient.id,
            service_id=payload.service_id,
            period=f"{expected[0]}/{expected[-1]}",
            predicted_required_quantity=result.get("weekly_predicted_demand") or 0,
            available_quantity=result.get("usable_inventory") or 0,
            recommended_order_quantity=(result.get("recommendation") or {}).get("quantity") or 0,
            recommended_use_quantity=0,
            justification=_clip(explanation),
        )
        saved_id = saved.id

    return {
        "estimated": True,
        "order_created": False,
        "stock_source": stock_source,
        "aggregate_stock_quantity": aggregate_quantity,
        "lot_quantity_total": lot_total,
        "identity": identity,
        "saved_optimization_id": saved_id,
        "stored_justification_truncated": bool(payload.save and len(result.get("explanation") or "") > 255),
        "recommendation_result": result,
        "note": "Flexible quantity recommendation only. No purchase order was created.",
    }


def training_report() -> dict:
    shelf = _read_json(INTEGRATED_ROOT / "ai" / "results" / "metrics" / "shelf_life_metrics.json")
    shelf_test = (shelf or {}).get("test_selected") or {}
    return {
        "live": False,
        "label": "Saved training report. These figures are not live predictions and they are not calculated from restaurant operations.",
        "lstm": {
            "model_version": V6_MODEL_VERSION,
            "lookback": 14,
            "horizon": 7,
            "ensemble_checkpoints": [
                "checkpoint_best_s42.pt",
                "checkpoint_best_s43.pt",
                "checkpoint_best_s44.pt",
            ],
            "test_median_r2": None,
            "test_median_wape": None,
            "ingredients": 41,
            "evaluation_note": (
                "V6 evaluation metrics are not stored in the legacy metrics file. "
                "The retired 28-day LSTM figures are no longer reported."
            ),
        },
        "shelf_life": {
            "model_version": (shelf or {}).get("model_version"),
            "perishable_test_mae_days": (shelf_test.get("perishable_rows") or {}).get("mae"),
            "long_life_test_mae_days": (shelf_test.get("long_life_rows") or {}).get("mae"),
            "perishable_test_r2": (shelf_test.get("perishable_rows") or {}).get("r2"),
            "long_life_test_r2": (shelf_test.get("long_life_rows") or {}).get("r2"),
            "note": (
                "Perishable and long-life errors are reported separately. "
                "The saved file does not include the per-product 2019 means, so that baseline is not used at inference."
            ),
        },
    }


# ---------------------------------------------------------------------------
# V6 operational history adapter
# ---------------------------------------------------------------------------
def operational_history(db, catalog_body: dict, store: str, origin: date) -> list[dict]:
    """Build the original 14-column V6 history from real observations.

    Every required value is validated. If any day, product, unit or customer
    count is missing, an aggregated actionable error is raised instead of
    padding, renaming or guessing values.
    """
    fit_start = _parse_day(catalog_body["fit_start"], "V6 fit_start")
    if origin < fit_start:
        raise IntegrationError(
            422,
            {
                "code": "origin_before_fit_start",
                "message": (
                    f"The forecast origin {origin.isoformat()} precedes the V6 "
                    f"history start {fit_start.isoformat()}."
                ),
            },
        )
    days = [fit_start + timedelta(days=offset) for offset in range((origin - fit_start).days + 1)]
    products = catalog_body["products"]
    issues: list[dict] = []

    ingredients = db.query(Ingredient).all()
    by_name: dict[str, list[Ingredient]] = {}
    for item in ingredients:
        by_name.setdefault(item.name.strip().casefold(), []).append(item)
    product_to_ingredient: dict[str, Ingredient] = {}
    for product in products:
        matches = by_name.get(product["name"].strip().casefold(), [])
        if len(matches) != 1:
            issues.append(
                {
                    "code": "ingredient_identity",
                    "product_id": product["ai_product_id"],
                    "product_name": product["name"],
                    "message": (
                        f"Expected exactly one ingredient named {product['name']!r}; "
                        f"found {len(matches)}."
                    ),
                }
            )
            continue
        ingredient = matches[0]
        compatible, _note = units_compatible(ingredient.unit_of_measure, product["unit"])
        if not compatible:
            issues.append(
                {
                    "code": "ingredient_unit",
                    "product_id": product["ai_product_id"],
                    "product_name": product["name"],
                    "message": (
                        f"Ingredient unit {ingredient.unit_of_measure!r} is not compatible "
                        f"with V6 unit {product['unit']!r}."
                    ),
                }
            )
            continue
        product_to_ingredient[product["ai_product_id"]] = ingredient

    if issues:
        raise _operational_error(catalog_body, store, fit_start, origin, issues)

    ingredient_ids = [item.id for item in product_to_ingredient.values()]
    rows = (
        db.query(Consumption)
        .filter(
            Consumption.ingredient_id.in_(ingredient_ids),
            Consumption.period_start >= datetime.combine(fit_start, time.min),
            Consumption.period_start < datetime.combine(origin + timedelta(days=1), time.min),
        )
        .all()
    )
    quantity_by_key: dict[tuple[int, date], float] = {}
    ingredient_by_id = {item.id: item for item in product_to_ingredient.values()}
    non_daily = 0
    for row in rows:
        start_day = row.period_start.date() if row.period_start else None
        end_day = row.period_end.date() if row.period_end else None
        if start_day is None or start_day != end_day:
            non_daily += 1
            continue
        ingredient = ingredient_by_id.get(row.ingredient_id)
        if ingredient is None:
            continue
        if row.unit_of_measure and row.unit_of_measure != ingredient.unit_of_measure:
            issues.append(
                {
                    "code": "consumption_unit",
                    "ingredient_id": ingredient.id,
                    "day": start_day.isoformat(),
                    "message": (
                        f"Consumption unit {row.unit_of_measure!r} does not match "
                        f"ingredient unit {ingredient.unit_of_measure!r}."
                    ),
                }
            )
            continue
        key = (row.ingredient_id, start_day)
        if key in quantity_by_key:
            issues.append(
                {
                    "code": "duplicate_consumption",
                    "ingredient_id": ingredient.id,
                    "day": start_day.isoformat(),
                    "message": "More than one daily consumption record exists for this ingredient and day.",
                }
            )
            continue
        quantity_by_key[key] = float(row.real_quantity or 0.0)

    missing: list[str] = []
    for product in products:
        ingredient = product_to_ingredient[product["ai_product_id"]]
        for day in days:
            if (ingredient.id, day) not in quantity_by_key:
                missing.append(f"{product['ai_product_id']}@{day.isoformat()}")
    if missing:
        issues.append(
            {
                "code": "missing_consumption_history",
                "message": (
                    "The operational database does not contain one single-day consumption "
                    "record for every required ingredient and calendar day."
                ),
                "missing_count": len(missing),
                "required_count": len(products) * len(days),
                "examples": missing[:10],
                "multi_day_records_ignored": non_daily,
            }
        )

    customer_counts = _customer_counts(db, store, days, issues)
    if issues:
        raise _operational_error(catalog_body, store, fit_start, origin, issues)

    history: list[dict] = []
    for day in days:
        for product in products:
            ingredient = product_to_ingredient[product["ai_product_id"]]
            history.append(
                {
                    "DATE": day.isoformat(),
                    "RESTAURANT_ID": store,
                    "PRODUCT_ID": product["ai_product_id"],
                    "PRODUCT_NAME": product["name"],
                    "CATEGORY": ingredient.category or product.get("category") or "",
                    "UNIT": product["unit"],
                    "DAY_OF_WEEK": day.isoweekday(),
                    "MONTH": day.month,
                    "YEAR": day.year,
                    "IS_WEEKEND": int(day.weekday() >= 5),
                    "CUSTOMER_COUNT": customer_counts[day],
                    "PREDICTED_NEXT_QUALITY_LIMIT_DATE": "",
                    "QUOTED_SUPPLIER_UNIT_PRICE_MAD": 0.0,
                    "DAILY_QUANTITY_USED": quantity_by_key[(ingredient.id, day)],
                }
            )
    return history


def _operational_store(catalog_body: dict) -> str:
    store = (settings.forecast_store_id or "").strip()
    known = list(catalog_body.get("store_ids") or [])
    if not store:
        raise IntegrationError(
            422,
            {
                "code": "operational_store_not_configured",
                "message": (
                    "Operational V6 forecasting is selected but FORECAST_STORE_ID is empty. "
                    "Set it to the restaurant's trained V6 store identity. "
                    "The operational restaurant is never renamed to a simulation store."
                ),
                "supported_bundle_stores": known,
            },
        )
    if store not in known:
        raise IntegrationError(
            422,
            {
                "code": "unknown_operational_store",
                "message": (
                    f"Store {store!r} is not part of the V6 bundle. "
                    "An unknown restaurant cannot be renamed to SIM001 or any other store."
                ),
                "store_id": store,
                "supported_bundle_stores": known,
            },
        )
    return store


def _customer_counts(db, store: str, days: list[date], issues: list[dict]) -> dict[date, int]:
    source = _customer_count_source(db)
    if source is None:
        issues.append(
            {
                "code": "customer_history_source_missing",
                "message": (
                    "V6 needs a real customer count for every store and calendar day. "
                    f"The operational schema has no populated '{CUSTOMER_COUNT_TABLE}' "
                    f"table with columns {sorted(CUSTOMER_COUNT_COLUMNS)}."
                ),
                "required": sorted(CUSTOMER_COUNT_COLUMNS),
            }
        )
        return {}
    rows = db.execute(
        text(
            f"SELECT count_date, customer_count FROM {source} WHERE restaurant_id = :store"
        ),
        {"store": store},
    ).fetchall()
    values: dict[date, int] = {}
    day_set = set(days)
    duplicates: list[str] = []
    for count_date, customer_count in rows:
        day = count_date.date() if hasattr(count_date, "date") else date.fromisoformat(str(count_date)[:10])
        if day not in day_set:
            continue
        if day in values:
            duplicates.append(day.isoformat())
            continue
        values[day] = int(customer_count)
    missing = [day.isoformat() for day in days if day not in values]
    if duplicates:
        issues.append(
            {
                "code": "duplicate_customer_counts",
                "message": "More than one customer count exists for the same store and day.",
                "days": duplicates[:10],
            }
        )
    if missing:
        issues.append(
            {
                "code": "missing_customer_counts",
                "message": "Real customer counts are missing for some required days.",
                "missing_count": len(missing),
                "required_count": len(days),
                "examples": missing[:10],
            }
        )
    return values


def _customer_count_source(db) -> str | None:
    try:
        inspector = inspect(db.get_bind())
        if CUSTOMER_COUNT_TABLE not in set(inspector.get_table_names()):
            return None
        columns = {column["name"] for column in inspector.get_columns(CUSTOMER_COUNT_TABLE)}
    except Exception:
        return None
    if CUSTOMER_COUNT_COLUMNS.issubset(columns):
        return CUSTOMER_COUNT_TABLE
    return None


def _operational_error(catalog_body, store, fit_start, origin, issues):
    return IntegrationError(
        422,
        {
            "code": "operational_history_unavailable",
            "message": (
                "V6 cannot forecast from the operational database yet. "
                "Required real observations are missing. No date was shifted, "
                "no value was padded and no restaurant was renamed."
            ),
            "forecast_data_source": "operational",
            "store_id": store,
            "required": {
                "fit_start": fit_start.isoformat(),
                "forecast_origin": origin.isoformat(),
                "calendar_days": (origin - fit_start).days + 1,
                "products": len(catalog_body.get("products") or []),
                "customer_counts": True,
            },
            "issues": issues,
            "action": (
                "Load the complete daily consumption and customer-count history for the "
                "configured V6 store, or explicitly set FORECAST_DATA_SOURCE=simulation "
                "for the synthetic demonstration. A restaurant outside the V6 training "
                "stores requires retraining or calibration before operational use."
            ),
        },
    )


# ---------------------------------------------------------------------------
# Helpers shared with the quality model and the optimizer
# ---------------------------------------------------------------------------
def _validate_forecast(result: dict, identity: dict, requested_start: str | None) -> None:
    if result.get("product_id") != identity["ai_product_id"]:
        raise IntegrationError(503, "The model returned a different product id. The result was discarded.")
    if result.get("unit") != identity["model_unit"]:
        raise IntegrationError(503, "The model returned a different unit from the mapped product. The result was discarded.")
    daily = result.get("daily_predictions")
    if not isinstance(daily, list) or len(daily) != HORIZON:
        raise IntegrationError(503, "The V6 model did not return exactly seven daily predictions. The result was discarded.")
    start = _parse_day(result.get("forecast_start_date"), "forecast_start_date")
    if requested_start and start != _parse_day(requested_start, "forecast_start_date"):
        raise IntegrationError(503, "The V6 model returned a different forecast start date. The result was discarded.")
    expected = [(start + timedelta(days=offset)).isoformat() for offset in range(HORIZON)]
    if [row.get("date") for row in daily] != expected:
        raise IntegrationError(503, "The V6 forecast dates are not seven consecutive days. The result was discarded.")
    quantities = []
    for row in daily:
        value = row.get("quantity")
        if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise IntegrationError(503, "The V6 model returned a non-numeric quantity. The result was discarded.")
        if float(value) < 0:
            raise IntegrationError(503, "The V6 model returned a negative quantity. The result was discarded.")
        quantities.append(float(value))
    if abs(sum(quantities) - float(result.get("weekly_total") or 0.0)) > 0.002:
        raise IntegrationError(503, "The V6 weekly total does not equal the sum of the seven days. The result was discarded.")


def _merge_products(forecast, shelf) -> list[dict]:
    demand_products = {item["ai_product_id"]: item for item in (forecast or {}).get("products", [])}
    shelf_products = {item["ai_product_id"]: item for item in (shelf or {}).get("products", [])}
    merged = []
    for product_id in sorted(set(demand_products) | set(shelf_products)):
        left = demand_products.get(product_id)
        right = shelf_products.get(product_id)
        if left and right and left["name"] != right["name"]:
            continue
        model_unit = left["unit"] if left else None
        backend_unit = "unit" if model_unit == "pieces" else model_unit
        merged.append(
            {
                "ai_product_id": product_id,
                "name": (left or right)["name"],
                "model_unit": model_unit,
                "backend_unit": backend_unit,
                "category": right["category"] if right else None,
            }
        )
    return merged


def _ingredient(db, ingredient_id: int):
    ingredient = IngredientRepository(db).get_by_id(ingredient_id)
    if ingredient is None:
        raise IntegrationError(404, "Ingredient not found")
    return ingredient


def _optional_service(db, service_id):
    if service_id is None:
        return None
    service = ServiceRepository(db).get_by_id(service_id)
    if service is None:
        raise IntegrationError(404, "Service not found")
    return service


def _v6_product(ai_product_id: str, products: list[dict] | None = None) -> dict:
    catalog_products = products if products is not None else forecast_catalog()["products"]
    product_id = str(ai_product_id).strip()
    for product in catalog_products:
        if product["ai_product_id"] == product_id:
            return product
    known = ", ".join(product["ai_product_id"] for product in catalog_products)
    raise IntegrationError(422, f"Unknown V6 product id {product_id!r}. Known ids: {known}")


def _shelf_product(ai_product_id: str, required: bool) -> dict | None:
    try:
        catalog_body = shelf_catalog()
    except IntegrationError:
        if required:
            raise
        return None
    product_id = str(ai_product_id).strip()
    for product in catalog_body["products"]:
        if product["ai_product_id"] == product_id:
            return product
    if required:
        raise IntegrationError(422, f"Unknown quality-model product id {product_id!r}.")
    return None


def _reject_foreign_unit(unit, identity, label):
    if not unit or unit == identity["model_unit"]:
        return
    if units_compatible(unit, identity["model_unit"])[0]:
        return
    raise IntegrationError(422, f"{label} unit {unit!r} does not match {identity['model_unit']!r}.")


def _reject_placeholder(result):
    if isinstance(result, dict) and result.get("status") == "not_available":
        raise IntegrationError(503, result.get("message") or "The model is not available.")


def _parse_day(value: str, label: str):
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError as exc:
        raise IntegrationError(422, f"Could not parse {label}: {value}") from exc


def _period(start: str, daily) -> str:
    end = daily[-1]["date"] if daily else start
    return f"{start}/{end}"[:50]


def _clip(text: str) -> str:
    if len(text) <= 255:
        return text
    return text[:254] + "…"


def _read_json(path):
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
