"""Read-only StockWise tools for the assistant.

Purchase quantities always come from the existing purchasing optimizer. V6 is
the only demand model. Simulation purchasing uses an isolated simulated
inventory scenario and never reads operational stock for that calculation.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from app.ai import integration
from app.ai.assistant import components, simulation
from app.ai.assistant.tool_schemas import TOOL_SPECS
from app.ai.errors import IntegrationError
from app.ai.mapping import names_match
from app.core.configuration import settings
from app.models.consommation import Consumption
from app.models.ingredient import Ingredient
from app.models.lot import Lot
from app.models.plat import Plat
from app.models.recette import Recipe
from app.models.vente import Sale, SaleDetail
from app.repositories.consommation_repository import ConsommationRepository
from app.repositories.ingredient_repository import IngredientRepository
from app.repositories.lot_repository import LotRepository
from app.repositories.stock_repository import StockRepository
from app.schemas.ai_schema import (
    ManagerPurchaseRequest,
    PredictionGenerateRequest,
    PurchaseGenerateRequest,
    QualityEstimateRequest,
)
from app.services.inventory_service import InventoryService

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


def _find_many(db, names) -> tuple[list, list[str]]:
    found = []
    missing = []
    for name in names or []:
        ingredient, error = _find_ingredient(db, name)
        if error:
            missing.append(str(name))
        elif ingredient not in found:
            found.append(ingredient)
    return found, missing


def _inventory_row(db, ingredient) -> dict:
    stock = StockRepository(db).get_by_ingredient_id(ingredient.id)
    quantity = float(stock.quantity) if stock is not None else None
    minimum = float(ingredient.min_threshold or 0)
    if quantity is None:
        status = "not_recorded"
    elif quantity <= 0:
        status = "out"
    elif quantity <= minimum:
        status = "low"
    else:
        status = "ok"
    lots = db.query(Lot).filter(Lot.ingredient_id == ingredient.id).all()
    return {
        "ingredient_name": ingredient.name,
        "unit": ingredient.unit_of_measure,
        "stock": quantity,
        "minimum": minimum,
        "low_stock": quantity is not None and quantity <= minimum,
        "status": status,
        "stock_recorded": stock is not None,
        "lots": [
            {
                "lot_id": lot.id,
                "quantity": float(lot.quantity or 0),
                "official_expiration": _day(lot.expiration_date),
                "estimated_quality_limit": _day(lot.estimated_limit_date),
                "supplier_name": lot.supplier,
            }
            for lot in lots[:8]
        ],
        "note": "Aggregate stock and lot quantities are separate. They were not added together.",
    }


def get_inventory(db, arguments: dict) -> dict:
    name = arguments.get("ingredient_name")
    if name:
        ingredient, error = _find_ingredient(db, name)
        if error:
            return error
        rows = [_inventory_row(db, ingredient)]
    else:
        rows = [_inventory_row(db, item) for item in IngredientRepository(db).get_all()]
    low = sum(1 for row in rows if row["status"] in {"low", "out", "not_recorded"})
    if len(rows) == 1:
        row = rows[0]
        reply = (
            f"{row['ingredient_name']}: {row['stock']} {row['unit']} in stock, "
            f"minimum {row['minimum']} {row['unit']} ({row['status']})."
            if row["stock"] is not None
            else f"No stock record exists for {row['ingredient_name']}."
        )
    else:
        reply = f"{len(rows)} ingredients have stock records; {low} are at or below the minimum or missing."
    return {
        "ok": True,
        "record_type": "inventory",
        "reply": reply,
        "ingredients": rows,
        "components": [components.inventory_table(rows)],
    }


def get_low_stock(db, arguments: dict) -> dict:
    del arguments
    alerts = InventoryService(db).low_stock()
    rows = []
    for alert in alerts:
        ingredient = IngredientRepository(db).get_by_id(alert["ingredient_id"])
        if ingredient is None:
            continue
        rows.append(
            {
                "ingredient_name": ingredient.name,
                "unit": ingredient.unit_of_measure,
                "stock": float(alert.get("quantity") or 0),
                "minimum": float(alert.get("min_threshold") or 0),
                "low_stock": True,
                "status": "out" if float(alert.get("quantity") or 0) <= 0 else "low",
                "stock_recorded": bool(alert.get("stock_record")),
            }
        )
    return {
        "ok": True,
        "record_type": "low_stock",
        "reply": f"{len(rows)} ingredients are at or below their minimum threshold.",
        "ingredients": rows,
        "components": [components.inventory_table(rows, title="Low stock")],
    }


def _simulated_expiry_rows(within_days: int) -> list[dict]:
    today = simulation.REFERENCE_START
    limit = today + timedelta(days=int(within_days))
    batch = integration.simulation_batch(today.isoformat())
    rows = []
    for item in batch["products"]:
        for index, lot in enumerate(simulation.simulated_batches(item), start=1):
            expiry = date.fromisoformat(lot["official_expiry_date"])
            if expiry > limit:
                continue
            rows.append(
                {
                    "ingredient_name": item.get("product_name"),
                    "unit": "unit" if item.get("unit") == "pieces" else item.get("unit"),
                    "lot_id": f"SIM-{item['product_id']}-{index}",
                    "quantity": lot["quantity"],
                    "official_expiration": expiry.isoformat(),
                    "estimated_quality_limit": None,
                    "status": "expired" if expiry <= today else "expiring",
                    "days_left": (expiry - today).days,
                }
            )
    rows.sort(key=lambda row: (row["official_expiration"], row["ingredient_name"]))
    return rows


def get_expiring_lots(db, arguments: dict) -> dict:
    within_days = int(arguments.get("within_days") or 7)
    name = arguments.get("ingredient_name")
    if settings.forecast_data_source == "simulation":
        rows = _simulated_expiry_rows(within_days)
    else:
        rows = []
        for lot in LotRepository(db).get_all():
            if lot.expiration_date is None:
                continue
            expiry = lot.expiration_date.date()
            today = datetime.utcnow().date()
            if expiry > today + timedelta(days=within_days):
                continue
            ingredient = IngredientRepository(db).get_by_id(lot.ingredient_id)
            rows.append(
                {
                    "ingredient_name": ingredient.name if ingredient else None,
                    "unit": ingredient.unit_of_measure if ingredient else None,
                    "lot_id": lot.id,
                    "quantity": float(lot.quantity or 0),
                    "official_expiration": expiry.isoformat(),
                    "estimated_quality_limit": _day(lot.estimated_limit_date),
                    "status": "expired" if expiry < today else "expiring",
                    "days_left": (expiry - today).days,
                }
            )
        rows.sort(key=lambda row: (row["official_expiration"], row["ingredient_name"] or ""))
    if name:
        cleaned = str(name).strip().casefold()
        rows = [row for row in rows if str(row["ingredient_name"] or "").casefold() == cleaned]
        if not rows:
            return {"ok": False, "message": f"No lot named {name!r} expires within {within_days} days."}
    return {
        "ok": True,
        "record_type": "expiring_lots",
        "within_days": within_days,
        "reply": f"{len(rows)} lots are expired or expire within {within_days} days.",
        "lots": rows,
        "components": [components.expiring_lots(rows, within_days, simulation=settings.forecast_data_source == "simulation")],
        "simulation": settings.forecast_data_source == "simulation",
    }


def _public_forecast(item: dict, source: str) -> dict:
    result = dict(item)
    result["ingredient_name"] = item.get("database_name") or item.get("product_name")
    result["display_unit"] = item.get("backend_unit") or (
        "unit" if item.get("unit") == "pieces" else item.get("unit")
    )
    result["provenance"] = source
    return result


def _forecast_items(db, names, start) -> tuple[list[dict], list[str], dict]:
    batch = integration.batch_forecasts(db, start)
    items = batch["products"]
    missing = []
    if names:
        wanted = [str(name).strip().casefold() for name in names]
        selected = []
        for name in wanted:
            match = next(
                (
                    item
                    for item in items
                    if str(item.get("database_name") or item.get("product_name")).strip().casefold() == name
                ),
                None,
            )
            if match is None:
                missing.append(name)
            else:
                selected.append(match)
        items = selected
    source = "simulation" if batch.get("demo_data") else "operational"
    return [_public_forecast(item, source) for item in items], missing, batch


def get_demand_forecast(db, arguments: dict) -> dict:
    names = []
    if arguments.get("ingredient_names"):
        names = list(arguments["ingredient_names"])
    elif arguments.get("ingredient_name"):
        names = [arguments["ingredient_name"]]
    start = arguments.get("forecast_start_date")
    if not names:
        return {"ok": False, "message": "Provide one or more exact ingredient names."}
    try:
        items, missing, batch = _forecast_items(db, names, start)
    except IntegrationError as exc:
        return {"ok": False, "message": _error_text(exc)}
    if not items:
        return {"ok": False, "message": f"No supported ingredient matched: {', '.join(missing)}."}
    if len(items) == 1:
        component = components.demand_forecast(items[0], items[0]["provenance"])
        reply = (
            f"{items[0]['ingredient_name']} weekly demand is {items[0]['weekly_total']} "
            f"{items[0]['display_unit']} for the week starting {items[0]['forecast_start_date']} "
            f"({items[0]['provenance']})."
        )
    else:
        component = components.demand_comparison(items, items[0]["provenance"])
        reply = "Seven-day demand: " + ", ".join(
            f"{item['ingredient_name']} {item['weekly_total']} {item['display_unit']}" for item in items
        ) + "."
    return {
        "ok": True,
        "record_type": "lstm_forecast",
        "reply": reply,
        "forecasts": items,
        "missing": missing,
        "model_version": batch.get("model_version"),
        "data_provenance": batch.get("data_provenance"),
        "synthetic": bool(batch.get("demo_data")),
        "components": [component],
    }


def get_shortage_analysis(db, arguments: dict) -> dict:
    if settings.forecast_data_source == "simulation":
        result = simulation.build_simulation_shortages(db)
        return {
            "ok": True,
            "record_type": "shortage_analysis",
            "reply": result["reply"],
            "components": result["components"],
            "simulation": True,
        }
    start = arguments.get("forecast_start_date")
    if not start:
        return {"ok": False, "message": "forecast_start_date is required in operational mode."}
    try:
        items, _missing, batch = _forecast_items(db, None, start)
    except IntegrationError as exc:
        return {"ok": False, "message": _error_text(exc)}
    rows = []
    for item in items:
        if item.get("ingredient_id") is None:
            continue
        stock = StockRepository(db).get_by_ingredient_id(item["ingredient_id"])
        quantity = float(stock.quantity) if stock is not None else 0.0
        weekly = float(item["weekly_total"])
        shortage = max(0.0, weekly - quantity)
        if shortage <= 0 and quantity > 0:
            continue
        rows.append(
            {
                "ingredient_name": item["ingredient_name"],
                "unit": item["display_unit"],
                "stock": round(quantity, 3),
                "weekly_demand": round(weekly, 3),
                "shortage": round(shortage, 3),
                "coverage": round(quantity / weekly, 3) if weekly > 0 else None,
                "status": "out" if quantity <= 0 else "shortage",
            }
        )
    rows.sort(key=lambda row: (-float(row["shortage"]), row["ingredient_name"]))
    return {
        "ok": True,
        "record_type": "shortage_analysis",
        "reply": f"{len(rows)} ingredients may not cover the next seven days.",
        "items": rows,
        "components": [components.stock_risk(rows, simulation=False)],
        "simulation": False,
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
        estimate = integration.estimate_quality(db, lot.id, payload)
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


def _card_from_result(result: dict) -> dict:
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
    safety = float(arguments.get("safety_stock") or 0.0)
    if settings.forecast_data_source == "simulation":
        result = simulation.build_simulation_recommendation(db, ingredient.name, safety)
        if result is None:
            return {"ok": False, "message": f"{ingredient.name} is not supported by V6."}
        card = (result.get("recommendations") or [None])[0]
        return {
            "ok": True,
            "record_type": "optimizer_recommendation",
            "recommendation": card,
            "reply": result["reply"],
            "components": result["components"],
            "context_patch": result.get("context_patch") or {},
            "purchase_order_created": False,
            "simulation": True,
        }
    requested = arguments.get("requested_delivery_date")
    if requested in (None, ""):
        requested = datetime.now().date().isoformat()
    try:
        result = integration.recommend_for_manager(
            db,
            ManagerPurchaseRequest(
                ingredient_id=ingredient.id,
                requested_delivery_date=str(requested)[:10],
                safety_stock=safety,
            ),
        )
    except IntegrationError as exc:
        return {"ok": False, "message": _error_text(exc), "recommendation": None}
    card = _card_from_result(result)
    item = {
        **card,
        "predicted_demand": result["predicted_demand"],
        "usable_stock": result["usable_stock"],
        "safety_stock": safety,
        "delivery_date": card.get("requested_delivery_date"),
    }
    return {
        "ok": True,
        "record_type": "optimizer_recommendation",
        "recommendation": card,
        "reply": result.get("explanation") or "Recommendation calculated.",
        "components": [components.purchasing_recommendation(item, simulation=False)],
        "context_patch": {
            "active_ingredient_name": result["ingredient_name"],
            "active_unit": result["unit"],
            "last_purchase": {
                "ingredient_name": result["ingredient_name"],
                "unit": result["unit"],
                "recommended_quantity": result["recommended_quantity"],
                "predicted_demand": result["predicted_demand"],
                "usable_stock": result["usable_stock"],
                "safety_stock": safety,
                "explanation": result.get("explanation") or "",
                "simulation": False,
            },
            "last_intent": "recommendation",
        },
        "purchase_order_created": False,
        "simulation": False,
    }


def _operational_plan(db, safety_stock: float, ingredient_names=None) -> dict:
    start = datetime.now().date()
    try:
        items, _missing, batch = _forecast_items(db, ingredient_names, start.isoformat())
        if batch.get("demo_data"):
            return {"ok": False, "message": "Operational plan refused: the demand source is simulation."}
    except IntegrationError as exc:
        return {"ok": False, "message": _error_text(exc)}
    rows = []
    skipped = []
    for item in items:
        if item.get("ingredient_id") is None:
            skipped.append({"ingredient_name": item["ingredient_name"], "reason": "No database ingredient matches this V6 product."})
            continue
        lots = db.query(Lot).filter(Lot.ingredient_id == item["ingredient_id"]).all()
        use_lots = any(float(lot.quantity or 0) > 0 for lot in lots)
        try:
            purchase = integration.generate_purchase(
                db,
                PurchaseGenerateRequest(
                    ingredient_id=item["ingredient_id"],
                    ai_product_id=item["product_id"],
                    planning_start_date=start.isoformat(),
                    daily_predictions=item["daily_predictions"],
                    safety_stock=safety_stock,
                    closed_weekdays=[],
                    suppliers=[],
                    incoming_deliveries=[],
                    use_lot_quantities=use_lots,
                    save=False,
                    forecast_provenance="operational",
                ),
            )
        except IntegrationError as exc:
            skipped.append({"ingredient_name": item["ingredient_name"], "reason": _error_text(exc)})
            continue
        result = purchase["recommendation_result"]
        recommendation = result.get("recommendation") or {}
        rows.append(
            {
                "ingredient_name": item["ingredient_name"],
                "unit": item["display_unit"],
                "predicted_demand": result.get("weekly_predicted_demand"),
                "usable_stock": result.get("usable_inventory"),
                "safety_stock": safety_stock,
                "recommended_quantity": recommendation.get("quantity"),
                "purchase_needed": bool(recommendation.get("purchase_needed")),
                "delivery_date": recommendation.get("expected_delivery_date"),
                "estimated_cost": recommendation.get("estimated_total_cost"),
                "supplier": recommendation.get("supplier"),
                "explanation": result.get("explanation") or "",
                "warnings": result.get("warnings") or [],
            }
        )
    rows.sort(key=lambda row: (not row["purchase_needed"], -float(row.get("recommended_quantity") or 0)))
    summary = {
        "ingredients_considered": len(items),
        "ingredients_calculated": len(rows),
        "ingredients_skipped": len(skipped),
        "purchase_needed_count": sum(1 for row in rows if row["purchase_needed"]),
        "estimated_total_cost": None,
        "currency": "MAD",
        "quantities_note": "Quantities stay in each ingredient's own unit and are not summed together.",
    }
    return {
        "ok": True,
        "record_type": "purchasing_plan",
        "reply": (
            f"Operational plan from {start.isoformat()}: {summary['ingredients_calculated']} ingredients calculated, "
            f"{summary['purchase_needed_count']} need a purchase."
        ),
        "items": rows,
        "skipped": skipped,
        "summary": summary,
        "forecast_start_date": start.isoformat(),
        "components": [
            components.purchasing_plan(
                rows,
                summary,
                simulation=False,
                forecast_start_date=start.isoformat(),
                delivery_date=start.isoformat(),
            )
        ],
        "context_patch": {
            "last_plan": {
                "forecast_start_date": start.isoformat(),
                "delivery_date": start.isoformat(),
                "purchase_needed_count": summary["purchase_needed_count"],
                "estimated_total_cost": None,
                "top_purchases": [
                    {
                        "ingredient_name": row["ingredient_name"],
                        "quantity": row["recommended_quantity"],
                        "unit": row["unit"],
                    }
                    for row in rows
                    if row["purchase_needed"]
                ][:5],
                "simulation": False,
            },
            "last_purchase": None,
            "last_intent": "plan",
        },
        "simulation": False,
    }


def get_purchasing_plan(db, arguments: dict) -> dict:
    safety = float(arguments.get("safety_stock") or 0.0)
    names = arguments.get("ingredient_names")
    if settings.forecast_data_source == "simulation":
        result = simulation.build_simulation_plan(db, safety, names)
        return {
            "ok": True,
            "record_type": "purchasing_plan",
            "reply": result["reply"],
            "components": result["components"],
            "recommendations": result["recommendations"],
            "context_patch": result.get("context_patch") or {},
            "purchase_order_created": False,
            "simulation": True,
        }
    return _operational_plan(db, safety, names)


def get_sales_summary(db, arguments: dict) -> dict:
    query = db.query(Sale)
    start = arguments.get("start_date")
    end = arguments.get("end_date")
    if start:
        query = query.filter(Sale.sale_date >= datetime.combine(date.fromisoformat(start), datetime.min.time()))
    if end:
        query = query.filter(Sale.sale_date <= datetime.combine(date.fromisoformat(end), datetime.max.time()))
    sales = query.order_by(Sale.sale_date.asc()).all()
    if not sales:
        return {"ok": True, "record_type": "sales_summary", "reply": "No recorded sales are available.", "total": 0.0, "points": [], "components": [components.sales_trend([], 0.0)]}
    totals = {}
    for sale in sales:
        day = sale.sale_date.date().isoformat() if sale.sale_date else None
        if day is None:
            continue
        totals[day] = round(totals.get(day, 0.0) + float(sale.total_amount or 0), 2)
    points = [{"date": day, "total": total} for day, total in sorted(totals.items())]
    total = round(sum(point["total"] for point in points), 2)
    return {
        "ok": True,
        "record_type": "sales_summary",
        "start_date": points[0]["date"] if points else None,
        "end_date": points[-1]["date"] if points else None,
        "reply": f"Recorded sales total {total} MAD across {len(points)} day(s).",
        "total": total,
        "points": points,
        "components": [components.sales_trend(points, total)],
    }


def get_popular_dishes(db, arguments: dict) -> dict:
    limit = int(arguments.get("limit") or 10)
    grouped = {}
    for detail in db.query(SaleDetail).all():
        plat = db.query(Plat).filter(Plat.id == detail.plat_id).first()
        name = plat.name if plat else f"Dish {detail.plat_id}"
        bucket = grouped.setdefault(name, {"dish_name": name, "quantity_sold": 0.0, "revenue": 0.0})
        bucket["quantity_sold"] += float(detail.quantity_sold or 0)
        bucket["revenue"] += float(detail.total_amount or 0)
    rows = sorted(grouped.values(), key=lambda row: (-row["quantity_sold"], row["dish_name"]))[:limit]
    for row in rows:
        row["quantity_sold"] = round(row["quantity_sold"], 3)
        row["revenue"] = round(row["revenue"], 2)
    return {
        "ok": True,
        "record_type": "popular_dishes",
        "reply": (
            f"Top dish: {rows[0]['dish_name']} with {rows[0]['quantity_sold']} sold."
            if rows else "No recorded sale lines are available."
        ),
        "dishes": rows,
        "components": [components.popular_dishes(rows)],
    }


def get_consumption_summary(db, arguments: dict) -> dict:
    limit = int(arguments.get("limit") or 20)
    ingredient_name = arguments.get("ingredient_name")
    ingredient = None
    if ingredient_name:
        ingredient, error = _find_ingredient(db, ingredient_name)
        if error:
            return error
    grouped = {}
    for row in ConsommationRepository(db).get_all():
        if ingredient is not None and row.ingredient_id != ingredient.id:
            continue
        item = IngredientRepository(db).get_by_id(row.ingredient_id)
        name = item.name if item else f"Ingredient {row.ingredient_id}"
        unit = row.unit_of_measure or (item.unit_of_measure if item else "")
        bucket = grouped.setdefault(
            (name, unit),
            {"ingredient_name": name, "unit": unit, "real_quantity": 0.0, "theoretical_quantity": 0.0, "records": 0},
        )
        bucket["real_quantity"] += float(row.real_quantity or 0)
        bucket["theoretical_quantity"] += float(row.theoretical_quantity or 0)
        bucket["records"] += 1
    rows = sorted(grouped.values(), key=lambda row: (-row["real_quantity"], row["ingredient_name"]))[:limit]
    for row in rows:
        row["real_quantity"] = round(row["real_quantity"], 3)
        row["theoretical_quantity"] = round(row["theoretical_quantity"], 3)
    return {
        "ok": True,
        "record_type": "consumption_summary",
        "reply": f"{len(rows)} ingredient/unit consumption groups are recorded.",
        "items": rows,
        "components": [components.consumption_summary(rows)],
    }


def get_recipes(db, arguments: dict) -> dict:
    dish_name = arguments.get("dish_name")
    rows = []
    for recipe in db.query(Recipe).all():
        plat = db.query(Plat).filter(Plat.id == recipe.plat_id).first()
        name = plat.name if plat else f"Dish {recipe.plat_id}"
        if dish_name and str(dish_name).strip().casefold() not in name.casefold():
            continue
        ingredients = []
        for detail in recipe.details:
            ingredient = IngredientRepository(db).get_by_id(detail.ingredient_id)
            ingredients.append(
                {
                    "ingredient_name": ingredient.name if ingredient else f"Ingredient {detail.ingredient_id}",
                    "quantity": round(float(detail.quantity_required or 0), 3),
                    "unit": detail.unit_of_measure,
                }
            )
        rows.append({"dish_name": name, "recipe_name": recipe.name, "ingredients": ingredients})
    if not rows:
        return {"ok": False, "message": f"No recipe matched {dish_name!r}."}
    return {
        "ok": True,
        "record_type": "recipes",
        "reply": f"{len(rows)} recipes are recorded.",
        "recipes": rows,
        "components": [components.recipes(rows)],
    }


def get_operations_dashboard(db, arguments: dict) -> dict:
    del arguments
    alerts = InventoryService(db).low_stock()
    expired = LotRepository(db).expired()
    soon = LotRepository(db).expiring_soon()
    consumption = {}
    for row in ConsommationRepository(db).get_all():
        unit = row.unit_of_measure or ""
        consumption[unit] = round(consumption.get(unit, 0.0) + float(row.real_quantity or 0), 3)
    items = [
        {"label": "Low stock", "value": len(alerts), "unit": "ingredients"},
        {"label": "Expired lots", "value": len(expired), "unit": "lots"},
        {"label": "Expiring within 7 days", "value": len(soon), "unit": "lots"},
    ] + [
        {"label": f"Recorded consumption ({unit})", "value": total, "unit": unit}
        for unit, total in sorted(consumption.items())
    ]
    return {
        "ok": True,
        "record_type": "operations_dashboard",
        "reply": f"Low stock: {len(alerts)}. Expired lots: {len(expired)}. Expiring within 7 days: {len(soon)}.",
        "kpis": items,
        "components": [components.kpi_summary(items, note="Quantities are kept in separate units and are not combined.")],
    }


_DISPATCH = {
    "get_inventory": get_inventory,
    "get_low_stock": get_low_stock,
    "get_expiring_lots": get_expiring_lots,
    "get_demand_forecast": get_demand_forecast,
    "get_shortage_analysis": get_shortage_analysis,
    "get_quality_life": get_quality_life,
    "generate_purchase_recommendation": generate_purchase_recommendation,
    "get_purchasing_plan": get_purchasing_plan,
    "get_sales_summary": get_sales_summary,
    "get_popular_dishes": get_popular_dishes,
    "get_consumption_summary": get_consumption_summary,
    "get_recipes": get_recipes,
    "get_operations_dashboard": get_operations_dashboard,
}

_ARG_MODELS = {name: model for name, _description, model in TOOL_SPECS}


def _definition(name: str, description: str, model) -> dict:
    schema = model.model_json_schema()
    schema.pop("title", None)
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": schema},
    }


TOOL_DEFINITIONS = [_definition(name, description, model) for name, description, model in TOOL_SPECS]


def run_tool(db, name: str, arguments: dict) -> dict:
    function = _DISPATCH.get(name)
    model = _ARG_MODELS.get(name)
    if function is None or model is None:
        return {"ok": False, "message": "That action is not available. Purchase orders, stock changes and sales changes are not allowed."}
    if not isinstance(arguments, dict):
        return {"ok": False, "message": "The tool arguments were not valid."}
    try:
        validated = model.model_validate(arguments)
    except ValueError as exc:
        return {"ok": False, "message": f"Invalid arguments for {name}: {exc}"}
    return function(db, validated.model_dump(exclude_none=True))
