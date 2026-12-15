"""Rule-based purchasing recommendations for one ingredient and one week.

The function does not call the LSTM or the XGBoost model. Those models, or a
historical-mean fallback, are passed in as ordinary numbers.

Purchase quantities are the calculated amounts. Kilograms and liters stay
decimal. Pieces are rounded up to a whole number. There is no supplier pack size.
"""

import math
from copy import deepcopy
from datetime import date, datetime, timedelta


EPS = 1e-9
HORIZON_DAYS = 7
OUTSTANDING_STATUSES = {"ordered", "confirmed", "in_transit", "outstanding"}
PERISHABLE_CATEGORIES = {
    "Vegetables",
    "Meat",
    "Seafood",
    "Herbs",
    "Dairy & Eggs",
    "Bakery",
}
# Monday = 0, the same convention as the demand model.
DAY_NAMES = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def recommend_purchase(demand_forecast, inventory, incoming_deliveries, suppliers, config):
    """Recommend at most one purchase for the seven-day horizon.

    Official expiration dates remove stock from the daily projection.
    A predicted quality-life value only creates a warning. It does not discard stock
    and it must not be used to extend an official expiration date.
    """
    start = _parse_date(config["planning_start_date"])
    horizon = int(config.get("horizon_days", HORIZON_DAYS))
    if horizon != HORIZON_DAYS:
        raise ValueError("This MVP plans one seven-day horizon.")
    dates = [start + timedelta(days=offset) for offset in range(horizon)]
    safety_stock = max(0.0, float(config.get("safety_stock", 0.0)))
    closed_weekdays = _closed_weekdays(config.get("closed_weekdays"))

    product_id = str(demand_forecast["product_id"])
    ingredient = demand_forecast.get("product_name") or demand_forecast.get("ingredient") or product_id
    unit = str(demand_forecast["unit"])
    category = demand_forecast.get("category")
    _check_unit(unit, inventory.get("unit"), "inventory")

    demand = _demand_by_date(demand_forecast, dates, closed_weekdays)
    batches, expired_now, quality_warnings = _opening_batches(
        inventory, product_id, unit, start, dates, category
    )
    deliveries, ignored_deliveries = _deliveries_by_date(
        incoming_deliveries, product_id, unit, dates
    )

    projection = _project(dates, demand, batches, deliveries)
    weekly_demand = sum(demand.values())
    usable_inventory = sum(batch["quantity"] for batch in batches)
    eligible_incoming = sum(
        batch["quantity"]
        for day_batches in deliveries.values()
        for batch in day_batches
    )

    first_shortage = next((row for row in projection if row["shortage"] > EPS), None)
    ending_stock = projection[-1]["ending_stock"]
    if first_shortage is not None:
        need_date = _parse_date(first_shortage["date"])
    elif ending_stock + EPS < safety_stock:
        need_date = dates[-1]
    else:
        need_date = None

    supplier = None
    arrival = None
    late_for_first_shortage = False
    if need_date is not None and suppliers:
        supplier, arrival, late_for_first_shortage = _select_supplier(
            suppliers, product_id, unit, start, dates, need_date
        )

    if supplier is not None and arrival is not None:
        raw_quantity = _quantity_from_projection(projection, arrival, safety_stock)
    elif need_date is not None:
        # The buy quantity is the uncovered forecast. A missing supplier does not make that quantity zero.
        raw_quantity = _quantity_from_projection(projection, dates[0], safety_stock)
    else:
        raw_quantity = 0.0

    quantity = _order_quantity(raw_quantity, unit)
    purchase_needed = quantity > EPS
    if not purchase_needed:
        quantity = 0.0
        raw_quantity = 0.0

    priced = purchase_needed and supplier is not None and arrival is not None
    unit_price = 0.0
    total_cost = 0.0
    if priced:
        unit_price = float(supplier.get("unit_price", supplier.get("price_per_unit")))
        total_cost = _round_money(quantity * unit_price)
    warnings = []
    warnings.extend(expired_now)
    warnings.extend(_expiry_warnings(projection, unit))
    warnings.extend(quality_warnings)
    warnings.extend(ignored_deliveries)
    if priced and late_for_first_shortage:
        early_days = [
            row["date"]
            for row in projection
            if row["shortage"] > EPS and _parse_date(row["date"]) < arrival
        ]
        warnings.append(
            "The selected supplier arrives after "
            f"{early_days[0]}. Demand on {', '.join(early_days)} remains short. "
            f"The delivery on {arrival.isoformat()} covers only the later days."
        )

    explanation = _explain(
        ingredient=ingredient,
        unit=unit,
        weekly_demand=weekly_demand,
        usable_inventory=usable_inventory,
        eligible_incoming=eligible_incoming,
        safety_stock=safety_stock,
        quantity=quantity,
        purchase_needed=purchase_needed,
        supplier=supplier if priced else None,
        arrival=arrival if priced else None,
        first_shortage=first_shortage,
        late=late_for_first_shortage and priced,
        no_supplier=purchase_needed and not priced,
        raw_quantity=raw_quantity,
    )

    return {
        "product_id": product_id,
        "ingredient": ingredient,
        "unit": unit,
        "weekly_predicted_demand": _round_qty(weekly_demand, unit),
        "usable_inventory": _round_qty(usable_inventory, unit),
        "eligible_incoming_quantity": _round_qty(eligible_incoming, unit),
        "safety_stock": _round_qty(safety_stock, unit),
        "required_quantity": _round_qty(quantity, unit),
        "recommendation": {
            "purchase_needed": purchase_needed,
            "quantity": _round_qty(quantity, unit),
            "unit": unit,
            "supplier": None if not priced else supplier.get("supplier_name") or supplier.get("supplier_id"),
            "estimated_unit_price": None if not priced else unit_price,
            "estimated_total_cost": None if purchase_needed and not priced else total_cost,
            "expected_delivery_date": None if not priced else arrival.isoformat(),
        },
        "warnings": warnings,
        "explanation": explanation,
        "daily_projection": [_public_day(row) for row in projection],
    }


def _project(dates, demand, opening_batches, deliveries):
    """One pass over the week. Deliveries arrive before consumption. Expired stock is removed first."""
    stock = deepcopy(opening_batches)
    rows = []
    for day in dates:
        for batch in deliveries.get(day, []):
            stock.append(deepcopy(batch))
        expired_removed = _drop_expired(stock, day)
        available = _available(stock)
        consumed = _consume_fefo(stock, demand[day])
        shortage = max(0.0, demand[day] - consumed)
        rows.append(
            {
                "date": day.isoformat(),
                "delivered": sum(batch["quantity"] for batch in deliveries.get(day, [])),
                "expired_removed": expired_removed,
                "demand": demand[day],
                "consumed": consumed,
                "shortage": shortage,
                "ending_stock": _available(stock),
            }
        )
    return rows


def _quantity_from_projection(projection, arrival, safety_stock):
    """Fresh stock does not change which older batches are used first.

    Under earliest-expiry-first, shortages on and after the arrival date are
    exactly the gap a new delivery must fill. Safety stock is what should remain
    after the last day.
    """
    covered_shortage = 0.0
    for row in projection:
        if _parse_date(row["date"]) >= arrival:
            covered_shortage += row["shortage"]
    ending_stock = projection[-1]["ending_stock"]
    safety_gap = max(0.0, safety_stock - ending_stock)
    return max(0.0, covered_shortage + safety_gap)


def _select_supplier(suppliers, product_id, unit, start, dates, need_date):
    """Lowest price among suppliers who arrive in time. Otherwise the earliest arrival."""
    candidates = []
    for supplier in suppliers:
        if str(supplier.get("product_id", product_id)) != product_id:
            continue
        _check_unit(unit, supplier.get("unit"), "supplier")
        lead_time = int(supplier["lead_time_days"])
        if lead_time < 0:
            raise ValueError("lead_time_days cannot be negative.")
        arrival = start + timedelta(days=lead_time)
        price = float(supplier.get("unit_price", supplier.get("price_per_unit")))
        candidates.append((arrival, price, supplier))
    if not candidates:
        return None, None, False

    on_time = [item for item in candidates if item[0] <= need_date]
    if on_time:
        arrival, _, supplier = min(on_time, key=lambda item: (item[1], item[0]))
        return supplier, arrival, False

    within_week = [item for item in candidates if item[0] <= dates[-1]]
    if not within_week:
        return None, None, True
    arrival, _, supplier = min(within_week, key=lambda item: (item[0], item[1]))
    return supplier, arrival, True


def _opening_batches(inventory, product_id, unit, start, dates, category):
    if str(inventory.get("product_id", product_id)) != product_id:
        raise ValueError("Inventory product_id does not match the forecast.")
    raw_batches = inventory.get("batches")
    if not raw_batches:
        raw_batches = [
            {
                "quantity": inventory.get("quantity", 0.0),
                "official_expiry_date": inventory.get("official_expiry_date"),
            }
        ]

    usable = []
    warnings = []
    expired_quantity = 0.0
    for raw in raw_batches:
        quantity = float(raw.get("quantity", 0.0))
        if quantity <= EPS:
            continue
        expiry = _optional_date(raw.get("official_expiry_date"))
        if expiry is not None and expiry <= start:
            expired_quantity += quantity
            continue
        batch = {
            "quantity": quantity,
            "official_expiry": expiry,
            "predicted_limit": _predicted_limit(raw, start),
            "estimate_source": raw.get("estimate_source"),
        }
        usable.append(batch)
        warning = _quality_warning(batch, dates, category, unit)
        if warning:
            warnings.append(warning)

    expired_notes = []
    if expired_quantity > EPS:
        expired_notes.append(
            f"{_format_qty(expired_quantity, unit)} {unit} is already past its official expiration "
            "and is excluded from usable inventory."
        )
    return usable, expired_notes, warnings


def _quality_warning(batch, dates, category, unit):
    limit = batch.get("predicted_limit")
    if limit is None or limit > dates[-1]:
        return None
    source = batch.get("estimate_source")
    long_life = category is not None and category not in PERISHABLE_CATEGORIES
    if source == "historical_mean" or (long_life and source != "xgboost"):
        origin = "historical-mean quality estimate"
    else:
        origin = "predicted quality-life estimate"
    return (
        f"Advisory only: {_format_qty(batch['quantity'], unit)} {unit} has a {origin} "
        f"through {limit.isoformat()}. The stock was not discarded. "
        "This is not an official expiration date and must not extend a known use-by date."
    )


def _deliveries_by_date(incoming_deliveries, product_id, unit, dates):
    grouped = {day: [] for day in dates}
    notes = []
    start = dates[0]
    last = dates[-1]
    for delivery in incoming_deliveries or []:
        if str(delivery.get("product_id", product_id)) != product_id:
            continue
        status = str(delivery.get("status", "ordered")).strip().lower()
        quantity = float(delivery.get("quantity", 0.0))
        if status not in OUTSTANDING_STATUSES or quantity <= EPS:
            continue
        _check_unit(unit, delivery.get("unit"), "incoming delivery")
        arrival = _parse_date(delivery["expected_arrival_date"])
        if arrival > last:
            notes.append(
                f"A delivery of {_format_qty(quantity, unit)} {unit} on {arrival.isoformat()} "
                "is outside this horizon and was not counted."
            )
            continue
        # An overdue outstanding order is treated as available on the first planning day.
        arrival_day = start if arrival < start else arrival
        grouped[arrival_day].append(
            {
                "quantity": quantity,
                "official_expiry": _optional_date(delivery.get("official_expiry_date")),
                "predicted_limit": None,
                "estimate_source": None,
            }
        )
    return grouped, notes


def _demand_by_date(forecast, dates, closed_weekdays):
    supplied = {}
    for row in forecast["daily_predictions"]:
        supplied[_parse_date(row["date"])] = max(0.0, float(row["quantity"]))
    demand = {}
    for day in dates:
        quantity = supplied.get(day, 0.0)
        if day.weekday() in closed_weekdays:
            quantity = 0.0
        demand[day] = quantity
    return demand


def _drop_expired(stock, day):
    removed = 0.0
    kept = []
    for batch in stock:
        expiry = batch.get("official_expiry")
        if expiry is not None and expiry <= day and batch["quantity"] > EPS:
            removed += batch["quantity"]
            continue
        kept.append(batch)
    stock[:] = kept
    return removed


def _consume_fefo(stock, amount):
    """Use the batch with the earliest official expiry first. Undated stock is used last."""
    remaining = amount
    consumed = 0.0
    order = sorted(
        stock,
        key=lambda batch: batch["official_expiry"] or date.max,
    )
    for batch in order:
        if remaining <= EPS:
            break
        take = min(batch["quantity"], remaining)
        batch["quantity"] -= take
        remaining -= take
        consumed += take
    stock[:] = [batch for batch in stock if batch["quantity"] > EPS]
    return consumed


def _available(stock):
    return sum(batch["quantity"] for batch in stock)


def _expiry_warnings(projection, unit):
    notes = []
    for row in projection:
        if row["expired_removed"] > EPS:
            notes.append(
                f"On {row['date']}, {_format_qty(row['expired_removed'], unit)} {unit} "
                "reach their official expiration and are removed before consumption."
            )
    return notes


def _public_day(row):
    return {
        "date": row["date"],
        "delivered": _round_half_up(row["delivered"], 3),
        "expired_removed": _round_half_up(row["expired_removed"], 3),
        "demand": _round_half_up(row["demand"], 3),
        "consumed": _round_half_up(row["consumed"], 3),
        "shortage": _round_half_up(row["shortage"], 3),
        "ending_stock": _round_half_up(row["ending_stock"], 3),
    }


def _predicted_limit(batch, start):
    if batch.get("predicted_quality_limit_date"):
        return _parse_date(batch["predicted_quality_limit_date"])
    if batch.get("predicted_remaining_days") is None:
        return None
    anchor = _parse_date(batch["assessment_date"]) if batch.get("assessment_date") else start
    reported = _round_half_up(max(0.0, float(batch["predicted_remaining_days"])), 1)
    return anchor + timedelta(days=int(_round_half_up(reported, 0)))


def _order_quantity(quantity, unit):
    if quantity <= EPS:
        return 0.0
    if unit.strip().lower() in {"piece", "pieces"}:
        return float(math.ceil(quantity - 1e-9))
    return quantity


def _explain(
    ingredient,
    unit,
    weekly_demand,
    usable_inventory,
    eligible_incoming,
    safety_stock,
    quantity,
    purchase_needed,
    supplier,
    arrival,
    first_shortage,
    late,
    no_supplier,
    raw_quantity,
):
    demand_text = _format_qty(weekly_demand, unit)
    inventory_text = _format_qty(usable_inventory, unit)
    incoming_text = _format_qty(eligible_incoming, unit)
    safety_text = _format_qty(safety_stock, unit)
    if no_supplier:
        quantity_text = _format_qty(quantity, unit)
        incoming = (
            f" Incoming stock of {incoming_text} {unit} was already counted."
            if eligible_incoming > EPS
            else ""
        )
        extra = (
            f" The amount also leaves {safety_text} {unit} in stock at the end of the week."
            if safety_stock > EPS
            else ""
        )
        return (
            f"Predicted use for {ingredient} is {demand_text} {unit}. "
            f"Usable stock is {inventory_text} {unit}.{incoming} "
            f"Buy {quantity_text} {unit} to cover the use that stock does not cover.{extra}"
        )
    if not purchase_needed:
        return (
            f"No purchase is needed for {ingredient}. Predicted demand is {demand_text} {unit}. "
            f"Usable inventory is {inventory_text} {unit} and eligible incoming stock is "
            f"{incoming_text} {unit}, which covers demand and {safety_text} {unit} of safety stock."
        )
    supplier_name = supplier.get("supplier_name") or supplier.get("supplier_id")
    quantity_text = _format_qty(quantity, unit)
    timing = (
        f"The first shortage is on {first_shortage['date']}. "
        if first_shortage is not None
        else "The purchase restores safety stock. "
    )
    late_text = (
        "This supplier cannot cover the shortage days before the delivery. "
        if late
        else "This supplier can deliver on or before the day the stock is needed. "
    )
    return (
        f"Predicted demand for {ingredient} is {demand_text} {unit}. "
        f"Usable inventory is {inventory_text} {unit}, eligible incoming stock is {incoming_text} {unit}, "
        f"and safety stock is {safety_text} {unit}. "
        f"{timing}{late_text}"
        f"Purchase {quantity_text} {unit} from {supplier_name}, arriving {arrival.isoformat()}. "
        + _piece_note(unit, raw_quantity, quantity)
        + "A manager must approve this recommendation before an order is placed."
    )


def _piece_note(unit, raw_quantity, quantity):
    if unit.strip().lower() not in {"piece", "pieces"}:
        return ""
    if quantity <= raw_quantity + 1e-6:
        return ""
    return (
        f"The calculated gap was {_format_qty(raw_quantity, 'kg')} pieces, "
        f"rounded up to {int(quantity)} pieces. "
    )


def _closed_weekdays(values):
    if not values:
        return set()
    closed = set()
    for value in values:
        if isinstance(value, str):
            closed.add(DAY_NAMES[value.strip().lower()])
        else:
            closed.add(int(value))
    return closed


def _check_unit(expected, actual, label):
    if actual is None:
        return
    if str(actual) != str(expected):
        raise ValueError(f"{label} unit {actual!r} does not match forecast unit {expected!r}.")


def _optional_date(value):
    if value in (None, ""):
        return None
    return _parse_date(value)


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def _round_half_up(value, decimals):
    scale = 10 ** decimals
    return math.floor(value * scale + 0.5) / scale


def _round_qty(value, unit):
    if str(unit).strip().lower() in {"piece", "pieces"} and abs(value - round(value)) < 1e-6:
        return int(round(value))
    return _round_half_up(float(value), 3)


def _round_money(value):
    return _round_half_up(value, 2)


def _format_qty(value, unit):
    rounded = _round_qty(value, unit)
    if isinstance(rounded, float) and rounded.is_integer():
        return str(int(rounded))
    return str(rounded)
