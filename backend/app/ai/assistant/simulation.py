"""Explicit, isolated simulation purchasing scenario.

Synthetic V6 demand is combined only with deterministic simulated inventory,
lots and supplier prices. The operational database is never read for stock in
this workflow and nothing is written or persisted. Reference date 2026-01-01 is
the verified V6 SIM001 forecast start.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.ai import integration
from app.ai.assistant import components
from app.ai.errors import IntegrationError
from app.ai.runtime import run_optimizer
from app.models.ingredient import Ingredient

REFERENCE_START = date(2026, 1, 1)
REFERENCE_DELIVERY = date(2026, 1, 2)
CLOSED_WEEKDAYS = [1]  # learned Tuesday closure in the SIM001 bundle
CURRENCY = "MAD"
LABEL = "Simulated scenario for the synthetic SIM001 dataset. Nothing was saved or ordered."


def _index(product_id: str) -> int:
    try:
        return int(str(product_id)[-3:])
    except (TypeError, ValueError):
        return 1


def _display_unit(item: dict) -> str:
    return item.get("backend_unit") or ("unit" if item.get("unit") == "pieces" else item.get("unit"))


def _stock_quantity(item: dict) -> float:
    weekly = float(item.get("weekly_total") or 0.0)
    if weekly <= 0:
        return 0.0
    factor = (0.0, 0.18, 0.45, 0.75, 1.05)[_index(item["product_id"]) % 5]
    quantity = weekly * factor
    if item.get("unit") == "pieces":
        return float(int(round(quantity)))
    return round(quantity, 3)


def simulated_batches(item: dict) -> list[dict]:
    quantity = _stock_quantity(item)
    if quantity <= 0:
        return []
    first = round(quantity * 0.6, 3)
    second = round(quantity - first, 3)
    expiry1 = REFERENCE_START + timedelta(days=2 + _index(item["product_id"]) % 4)
    expiry2 = REFERENCE_START + timedelta(days=9 + _index(item["product_id"]) % 7)
    batches = []
    if first > 0:
        batches.append({"quantity": first, "official_expiry_date": expiry1.isoformat()})
    if second > 0:
        batches.append({"quantity": second, "official_expiry_date": expiry2.isoformat()})
    return batches


def _supplier(item: dict) -> dict:
    idx = _index(item["product_id"])
    return {
        "supplier_name": "Simulated market supplier",
        "product_id": item["product_id"],
        "unit": item["unit"],
        "unit_price": round(6.5 + (idx * 1.7) % 21 + (idx % 3) * 0.25, 2),
        "lead_time_days": 1 if idx % 3 else 2,
    }


def _demand(item: dict) -> dict:
    return {
        "product_id": item["product_id"],
        "product_name": item["product_name"],
        "unit": item["unit"],
        "category": item.get("category"),
        "daily_predictions": [
            {"date": row["date"], "quantity": row["quantity"]}
            for row in item.get("daily_predictions") or []
        ],
    }


def _run_item(item: dict, safety_stock: float) -> tuple[dict | None, dict | None]:
    inventory = {
        "product_id": item["product_id"],
        "unit": item["unit"],
        "batches": simulated_batches(item),
    }
    try:
        result = run_optimizer(
            _demand(item),
            inventory,
            [],
            [_supplier(item)],
            {
                "planning_start_date": REFERENCE_START.isoformat(),
                "horizon_days": 7,
                "safety_stock": float(safety_stock or 0.0),
                "closed_weekdays": CLOSED_WEEKDAYS,
            },
        )
    except IntegrationError as exc:
        return None, {
            "ingredient_name": item.get("database_name") or item.get("product_name"),
            "reason": str(exc.detail),
        }
    recommendation = result.get("recommendation") or {}
    first_shortage = next(
        (row["date"] for row in result.get("daily_projection") or [] if float(row.get("shortage") or 0) > 0),
        None,
    )
    display_unit = _display_unit(item)
    row = {
        "ingredient_name": item.get("database_name") or item.get("product_name"),
        "unit": display_unit,
        "predicted_demand": result.get("weekly_predicted_demand"),
        "usable_stock": result.get("usable_inventory"),
        "safety_stock": result.get("safety_stock"),
        "recommended_quantity": recommendation.get("quantity"),
        "purchase_needed": bool(recommendation.get("purchase_needed")),
        "delivery_date": recommendation.get("expected_delivery_date") or REFERENCE_DELIVERY.isoformat(),
        "estimated_cost": recommendation.get("estimated_total_cost"),
        "supplier": recommendation.get("supplier"),
        "first_shortage_date": first_shortage,
        "explanation": result.get("explanation") or "",
        "warnings": [warning for warning in (result.get("warnings") or []) if "not a purchase order" not in warning.lower()],
    }
    return row, None


def _selected_items(db, ingredient_names=None) -> list[dict]:
    batch = integration.batch_forecasts(db, REFERENCE_START.isoformat())
    items = batch["products"]
    if ingredient_names:
        wanted = {str(name).strip().casefold() for name in ingredient_names}
        items = [
            item
            for item in items
            if str(item.get("database_name") or item.get("product_name")).strip().casefold() in wanted
        ]
    return items


def build_simulation_plan(db, safety_stock: float = 0.0, ingredient_names=None) -> dict:
    items = _selected_items(db, ingredient_names)
    rows = []
    skipped = []
    missing = []
    if ingredient_names:
        found = {
            str(item.get("database_name") or item.get("product_name")).strip().casefold()
            for item in items
        }
        for name in ingredient_names:
            if str(name).strip().casefold() not in found:
                missing.append(name)
                skipped.append(
                    {"ingredient_name": name, "reason": "This ingredient is not supported by V6."}
                )
    for item in items:
        row, error = _run_item(item, safety_stock)
        if error:
            skipped.append(error)
        elif row:
            rows.append(row)
    rows.sort(key=lambda row: (not row["purchase_needed"], -float(row.get("recommended_quantity") or 0)))
    costs = [row["estimated_cost"] for row in rows if row.get("estimated_cost") is not None]
    summary = {
        "ingredients_considered": len(items) + len(missing),
        "ingredients_calculated": len(rows),
        "ingredients_skipped": len(skipped),
        "purchase_needed_count": sum(1 for row in rows if row["purchase_needed"]),
        "estimated_total_cost": round(sum(costs), 2) if costs else None,
        "currency": CURRENCY,
        "quantities_note": "Quantities stay in each ingredient's own unit and are not summed together.",
    }
    component = components.purchasing_plan(
        items=rows,
        summary=summary,
        simulation=True,
        forecast_start_date=REFERENCE_START.isoformat(),
        delivery_date=REFERENCE_DELIVERY.isoformat(),
    )
    top = [row for row in rows if row["purchase_needed"]][:4]
    top_text = "; ".join(
        f"{row['ingredient_name']} {row['recommended_quantity']} {row['unit']}" for row in top
    )
    reply = (
        f"Simulated purchasing plan for {REFERENCE_START.isoformat()} to "
        f"{(REFERENCE_START + timedelta(days=6)).isoformat()}: "
        f"{summary['ingredients_calculated']} ingredients calculated, "
        f"{summary['purchase_needed_count']} need a purchase"
    )
    if summary["estimated_total_cost"] is not None:
        reply += f", estimated cost {summary['estimated_total_cost']:.2f} {CURRENCY}"
    reply += "."
    if top_text:
        reply += f" Largest quantities: {top_text}."
    reply += f" {LABEL}"
    recommendations = [
        {
            "ingredient_name": row["ingredient_name"],
            "unit": row["unit"],
            "usable_stock": row["usable_stock"] or 0.0,
            "predicted_demand": row["predicted_demand"],
            "recommended_quantity": row["recommended_quantity"] or 0.0,
            "requested_delivery_date": row["delivery_date"],
            "estimated_cost": row["estimated_cost"],
            "explanation": row["explanation"],
            "warnings": row["warnings"],
            "source": "purchasing_optimizer_simulation",
        }
        for row in rows
        if row["purchase_needed"]
    ]
    context_patch = {
        "last_plan": {
            "forecast_start_date": REFERENCE_START.isoformat(),
            "delivery_date": REFERENCE_DELIVERY.isoformat(),
            "purchase_needed_count": summary["purchase_needed_count"],
            "estimated_total_cost": summary["estimated_total_cost"],
            "top_purchases": [
                {
                    "ingredient_name": row["ingredient_name"],
                    "quantity": row["recommended_quantity"],
                    "unit": row["unit"],
                }
                for row in rows
                if row["purchase_needed"]
            ][:5],
            "simulation": True,
        },
        "last_purchase": None,
        "last_intent": "plan",
    }
    return {
        "reply": reply,
        "components": [component],
        "recommendations": recommendations,
        "warnings": [],
        "tools_used": ["get_purchasing_plan"],
        "simulation": True,
        "language": "en",
        "context_patch": context_patch,
        "suggestions": [
            "Why do I need to buy that amount?",
            "Which ingredients may run out?",
            "What if I add 2 kg of safety stock?",
        ],
    }


def build_simulation_recommendation(db, ingredient_name: str, safety_stock: float = 0.0) -> dict | None:
    items = _selected_items(db, [ingredient_name])
    if not items:
        return None
    item = items[0]
    row, error = _run_item(item, safety_stock)
    if error:
        return {
            "reply": f"The simulated optimizer could not calculate {ingredient_name}: {error['reason']}",
            "components": [],
            "recommendations": [],
            "warnings": [error["reason"]],
            "tools_used": ["generate_purchase_recommendation"],
            "simulation": True,
            "language": "en",
            "context_patch": {},
        }
    component = components.purchasing_recommendation(row, simulation=True)
    quantity = row["recommended_quantity"] or 0.0
    if row["purchase_needed"]:
        reply = (
            f"Simulated recommendation for {row['ingredient_name']}: buy {quantity} {row['unit']} "
            f"for the week starting {REFERENCE_START.isoformat()}, with "
            f"{row['usable_stock']} {row['unit']} usable stock and "
            f"{row['predicted_demand']} {row['unit']} predicted demand."
        )
    else:
        reply = (
            f"No simulated purchase is needed for {row['ingredient_name']}: "
            f"{row['usable_stock']} {row['unit']} usable stock covers "
            f"{row['predicted_demand']} {row['unit']} predicted demand."
        )
    reply += f" {LABEL}"
    return {
        "reply": reply,
        "components": [component],
        "recommendations": [
            {
                "ingredient_name": row["ingredient_name"],
                "unit": row["unit"],
                "usable_stock": row["usable_stock"] or 0.0,
                "predicted_demand": row["predicted_demand"],
                "recommended_quantity": quantity,
                "requested_delivery_date": row["delivery_date"],
                "estimated_cost": row["estimated_cost"],
                "explanation": row["explanation"],
                "warnings": row["warnings"],
                "source": "purchasing_optimizer_simulation",
            }
        ],
        "warnings": [],
        "tools_used": ["generate_purchase_recommendation"],
        "simulation": True,
        "language": "en",
        "context_patch": {
            "active_ingredient_name": row["ingredient_name"],
            "active_unit": row["unit"],
            "last_purchase": {
                "ingredient_name": row["ingredient_name"],
                "unit": row["unit"],
                "recommended_quantity": quantity,
                "predicted_demand": row["predicted_demand"],
                "usable_stock": row["usable_stock"],
                "safety_stock": row["safety_stock"],
                "explanation": row["explanation"],
                "simulation": True,
            },
            "last_intent": "recommendation",
        },
    }


def build_simulation_shortages(db) -> dict:
    items = _selected_items(db)
    rows = []
    for item in items:
        weekly = float(item.get("weekly_total") or 0.0)
        stock = _stock_quantity(item)
        if weekly <= 0:
            continue
        shortage = max(0.0, weekly - stock)
        coverage = round(stock / weekly, 3) if weekly > 0 else None
        status = "out" if stock <= 0 else ("shortage" if shortage > 0 else "ok")
        if status == "ok" and coverage is not None and coverage < 1.25:
            status = "tight"
        rows.append(
            {
                "ingredient_name": item.get("database_name") or item.get("product_name"),
                "unit": _display_unit(item),
                "stock": round(stock, 3) if item.get("unit") != "pieces" else int(stock),
                "weekly_demand": round(weekly, 3),
                "shortage": round(shortage, 3) if item.get("unit") != "pieces" else int(round(shortage)),
                "coverage": coverage,
                "status": status,
            }
        )
    risky = [row for row in rows if row["status"] in {"out", "shortage"}]
    risky.sort(key=lambda row: (-float(row["shortage"] or 0), row["ingredient_name"]))
    component = components.stock_risk(risky, simulation=True)
    if risky:
        names = ", ".join(row["ingredient_name"] for row in risky[:6])
        reply = (
            f"{len(risky)} ingredients may not cover the next seven simulated days. "
            f"Largest gaps: {names}."
        )
    else:
        reply = "No simulated ingredient is projected to run short over the next seven days."
    reply += f" {LABEL}"
    return {
        "reply": reply,
        "components": [component],
        "recommendations": [],
        "warnings": [],
        "tools_used": ["get_shortage_analysis"],
        "simulation": True,
        "language": "en",
        "context_patch": {},
        "suggestions": ["What should I buy this week?", "Forecast tomato demand."],
    }
