"""Translate backend records into the existing model and optimizer inputs."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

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
    demo_history,
    lstm_catalog,
    predict_shelf_life,
    shelf_catalog,
)
from app.models.lot import Lot
from app.repositories.consommation_repository import ConsommationRepository
from app.repositories.ingredient_repository import IngredientRepository
from app.repositories.optimisation_repository import OptimisationRepository
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.stock_repository import StockRepository

LOOKBACK = 28
HORIZON = 7


def catalog() -> dict:
    lstm_error = None
    shelf_error = None
    lstm = None
    shelf = None
    try:
        lstm = lstm_catalog()
    except IntegrationError as exc:
        lstm_error = exc.detail
    try:
        shelf = shelf_catalog()
    except IntegrationError as exc:
        shelf_error = exc.detail

    products = _merge_products(lstm, shelf)
    return {
        "products": products,
        "packaging_types": (shelf or {}).get("packaging_types", []),
        "closed_weekdays": (lstm or {}).get("closed_weekdays", []),
        "lookback": (lstm or {}).get("lookback", LOOKBACK),
        "horizon": (lstm or {}).get("horizon", HORIZON),
        "demo_dataset": (lstm or {}).get("demo_dataset"),
        "lstm_model_version": (lstm or {}).get("model_version"),
        "shelf_model_version": (shelf or {}).get("model_version"),
        "historical_mean_baseline_saved": bool((shelf or {}).get("historical_mean_baseline_saved")),
        "unit_alias": {
            "backend_unit": "unit",
            "model_unit": "pieces",
            "quantity_converted": False,
        },
        "lstm_available": lstm is not None,
        "xgboost_available": shelf is not None,
        "errors": [item for item in (lstm_error, shelf_error) if item],
    }


def confirm_mapping(db, payload) -> dict:
    ingredient = _ingredient(db, payload.ingredient_id)
    product = _lstm_product(payload.ai_product_id)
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
            "message": "The ingredient name and unit already match this model product. No mapping entry was stored.",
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
    product = resolve_product_for_ingredient(ingredient, lstm_catalog()["products"], load_mappings())
    if product is None:
        raise IntegrationError(422, UNSUPPORTED_FORECAST)
    identity = resolve_identity(ingredient, product["ai_product_id"], product, load_mappings())
    return {"supported": True, **identity}


def generate_forecast(db, payload) -> dict:
    ingredient = _ingredient(db, payload.ingredient_id)
    _optional_service(db, payload.service_id)
    product_id = payload.ai_product_id
    if not product_id:
        product = resolve_product_for_ingredient(ingredient, lstm_catalog()["products"], load_mappings())
        if product is None:
            raise IntegrationError(422, UNSUPPORTED_FORECAST)
        product_id = product["ai_product_id"]
    product = _lstm_product(product_id)
    identity = resolve_identity(ingredient, product_id, product, load_mappings())

    if payload.history_source == "demo":
        if payload.history:
            raise IntegrationError(422, "Demo history replaces supplied history. Remove one of them.")
        if payload.save:
            raise IntegrationError(
                422,
                "Demonstration history cannot be saved as an operational prediction.",
            )
        demonstrated = demo_history(identity["ai_product_id"], payload.forecast_start_date)
        history = demonstrated["history"]
        forecast_start = demonstrated["forecast_start_date"]
        history_source = "demonstration_dataset"
        demo_meta = demonstrated
    elif payload.history_source == "consumption":
        if payload.history:
            raise IntegrationError(422, "Remove the supplied history when using recorded consumption.")
        if not payload.forecast_start_date:
            raise IntegrationError(422, "forecast_start_date is required when history comes from consumption records.")
        forecast_start = _parse_day(payload.forecast_start_date, "forecast_start_date").isoformat()
        history = _history_from_consumption(db, ingredient, forecast_start, identity["model_unit"])
        history_source = "consumption_records"
        demo_meta = None
    else:
        if not payload.forecast_start_date:
            raise IntegrationError(422, "forecast_start_date is required.")
        forecast_start = _parse_day(payload.forecast_start_date, "forecast_start_date").isoformat()
        history = _history_from_request(payload, forecast_start, identity["model_unit"])
        history_source = "request"
        demo_meta = None

    result = LSTMAdapter().request_prediction(
        {
            "ai_product_id": identity["ai_product_id"],
            "history": history,
            "forecast_start_date": forecast_start,
            "closed_weekdays": payload.closed_weekdays,
        }
    )
    _reject_placeholder(result)
    if result.get("unit") != identity["model_unit"]:
        raise IntegrationError(503, "The model returned a different unit from the mapped product. The result was discarded.")

    saved_id = None
    if payload.save:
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
        "demo_data": history_source == "demonstration_dataset",
        "history_source": history_source,
        "demo_dataset": demo_meta,
        "saved_prediction_id": saved_id,
        "saved_field": "predicted_quantity stores the seven-day total. The daily values are in this response.",
        "identity": identity,
        "forecast": result,
        "note": "Estimated forecast. This is not a recorded consumption and it does not change stock.",
    }


def _quality_products() -> list[dict]:
    return quality_identity_products(lstm_catalog()["products"], shelf_catalog()["products"])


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
    lstm_product = _lstm_product(product_id)
    if shelf_product["name"] != lstm_product["name"]:
        raise IntegrationError(422, "The demand model and the quality model do not agree on this product name.")
    catalog_product = {
        "ai_product_id": shelf_product["ai_product_id"],
        "name": shelf_product["name"],
        "unit": lstm_product["unit"],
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

    ingredient = _ingredient(db, payload.ingredient_id)
    product = resolve_product_for_ingredient(ingredient, lstm_catalog()["products"], load_mappings())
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
            history_source="consumption",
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
        ),
    )
    result = purchase["recommendation_result"]
    recommendation = result["recommendation"]
    identity = purchase["identity"]
    display_unit = identity["backend_unit"]
    warnings = []
    for warning in result.get("warnings") or []:
        text = str(warning)
        lowered = text.lower()
        if "not added together" in lowered or "not a purchase order" in lowered or "selected source" in lowered or "was not added" in lowered:
            continue
        if "supplier" in lowered:
            continue
        warnings.append(text)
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
        "note": "This is a quantity recommendation, not a purchase order. The forecast starts on the current seven-day window, not on the requested delivery date.",
    }


def generate_purchase(db, payload) -> dict:
    ingredient = _ingredient(db, payload.ingredient_id)
    _optional_service(db, payload.service_id)
    product = _lstm_product(payload.ai_product_id)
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
    metrics = INTEGRATED_ROOT / "ai" / "results" / "metrics"
    lstm = _read_json(metrics / "lstm_metrics.json")
    shelf = _read_json(metrics / "shelf_life_metrics.json")
    lstm_test = (lstm or {}).get("test_lstm") or {}
    shelf_test = (shelf or {}).get("test_selected") or {}
    return {
        "live": False,
        "label": "Saved training report. These figures are not live predictions and they are not calculated from restaurant operations.",
        "lstm": {
            "model_version": "lstm-demand-v1",
            "selected_model": (lstm or {}).get("selected_model"),
            "use_calendar": (lstm or {}).get("use_calendar"),
            "closed_weekdays": (lstm or {}).get("closed_weekdays"),
            "test_median_r2": lstm_test.get("median_r2"),
            "test_median_wape": lstm_test.get("median_wape"),
            "ingredients": lstm_test.get("n_ingredients"),
            "evaluation_note": (lstm or {}).get("evaluation"),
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


def _merge_products(lstm, shelf) -> list[dict]:
    lstm_products = {item["ai_product_id"]: item for item in (lstm or {}).get("products", [])}
    shelf_products = {item["ai_product_id"]: item for item in (shelf or {}).get("products", [])}
    merged = []
    for product_id in sorted(set(lstm_products) | set(shelf_products)):
        left = lstm_products.get(product_id)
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


def _lstm_product(ai_product_id: str) -> dict:
    catalog_body = lstm_catalog()
    product_id = str(ai_product_id).strip()
    for product in catalog_body["products"]:
        if product["ai_product_id"] == product_id:
            return product
    known = ", ".join(product["ai_product_id"] for product in catalog_body["products"])
    raise IntegrationError(422, f"Unknown model product id {product_id!r}. Known ids: {known}")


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


def _history_from_request(payload, forecast_start: str, model_unit: str):
    history = payload.history or []
    if len(history) != LOOKBACK:
        raise IntegrationError(
            422,
            "Supply the previous 28 daily quantities in chronological order. Missing days are not padded.",
        )
    start = _parse_day(forecast_start, "forecast_start_date")
    expected = [(start - timedelta(days=offset)).isoformat() for offset in range(LOOKBACK, 0, -1)]
    dates = [point.date[:10] if point.date else None for point in history]
    if any(dates):
        if any(day is None for day in dates):
            raise IntegrationError(422, "Either every history row has a date, or none do.")
        if dates != expected:
            raise IntegrationError(
                422,
                "History dates must be the 28 consecutive days immediately before the forecast start, oldest first.",
            )
    elif not payload.confirm_chronological_history:
        raise IntegrationError(
            422,
            "History has no dates. Confirm that the 28 numbers are oldest-first and end the day before the forecast start.",
        )
    values = []
    for index, point in enumerate(history, start=1):
        if point.quantity < 0:
            raise IntegrationError(422, f"History step {index} is negative.")
        if point.unit and point.unit not in {model_unit, "unit"}:
            raise IntegrationError(422, f"History step {index} uses unit {point.unit!r}, but {model_unit!r} is required.")
        if point.unit == "unit" and model_unit != "pieces":
            raise IntegrationError(422, f"History step {index} uses unit 'unit', but {model_unit!r} is required.")
        values.append({"quantity": point.quantity, "unit": model_unit})
    return values


def _history_from_consumption(db, ingredient, forecast_start: str, model_unit: str):
    start = _parse_day(forecast_start, "forecast_start_date")
    expected = [(start - timedelta(days=offset)).isoformat() for offset in range(LOOKBACK, 0, -1)]
    by_day = {}
    skipped = 0
    for row in ConsommationRepository(db).get_by_ingredient(ingredient.id):
        if row.unit_of_measure != ingredient.unit_of_measure:
            raise IntegrationError(
                422,
                f"A consumption record uses {row.unit_of_measure!r}, which does not match the ingredient unit.",
            )
        period_start = row.period_start.date().isoformat()
        period_end = row.period_end.date().isoformat()
        if period_start != period_end:
            skipped += 1
            continue
        if period_start not in expected:
            continue
        if period_start in by_day:
            raise IntegrationError(
                409,
                f"More than one daily consumption record exists on {period_start}. They were not added together.",
            )
        by_day[period_start] = float(row.real_quantity)
    missing = [day for day in expected if day not in by_day]
    if missing:
        raise IntegrationError(
            422,
            {
                "message": "The operational database does not contain 28 consecutive daily consumption records before the forecast start. No missing day was invented.",
                "single_day_records_found": len(by_day),
                "required": LOOKBACK,
                "multi_day_records_ignored": skipped,
                "first_missing_day": missing[0],
                "demo_available": True,
            },
        )
    return [{"date": day, "quantity": by_day[day], "unit": model_unit} for day in expected]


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
