"""Stdin/stdout boundary for the saved LSTM. The model files are not modified."""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "lstm_model.pth"
PREPROCESS_PATH = ROOT / "models" / "lstm_preprocessing.pkl"
DATASET_PATH = ROOT / "data" / "StockWise_LSTM_14_Columns_2022_2025.csv"


def emit(payload, status):
    sys.__stdout__.write(json.dumps(payload))
    return status


def fail(message, status_code):
    return emit({"ok": False, "error": message, "status_code": status_code}, 1)


def load_prep():
    import numpy  # noqa: F401  # required before unpickling numeric arrays
    import pickle

    with PREPROCESS_PATH.open("rb") as handle:
        return pickle.load(handle)


def catalog():
    prep = load_prep()
    products = []
    for product_id in prep["product_ids"]:
        item = prep["products"][product_id]
        products.append(
            {
                "ai_product_id": product_id,
                "name": item["name"],
                "unit": item["unit"],
            }
        )
    return {
        "model_version": prep["model_version"],
        "closed_weekdays": [int(day) for day in prep["closed_weekdays"]],
        "lookback": int(prep["lookback"]),
        "horizon": int(prep["horizon"]),
        "products": products,
        "demo_dataset": dataset_bounds(),
    }


def dataset_bounds():
    restaurants = set()
    first = None
    last = None
    with DATASET_PATH.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            restaurants.add(row["RESTAURANT_ID"])
            day = row["DATE"][:10]
            if first is None or day < first:
                first = day
            if last is None or day > last:
                last = day
    return {
        "source": DATASET_PATH.name,
        "first_date": first,
        "last_date": last,
        "restaurant_ids": sorted(restaurants),
        "label": "Demonstration history from the training dataset, not from the operational database.",
    }


def demo_history(request):
    product_id = str(request["product_id"]).strip()
    prep = load_prep()
    if product_id not in prep["products"]:
        raise ValueError(f"Unknown product_id {product_id!r}.")
    product = prep["products"][product_id]
    rows = []
    with DATASET_PATH.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["PRODUCT_ID"] == product_id:
                rows.append(row)
    if not rows:
        raise ValueError(f"The demonstration dataset has no rows for {product_id}.")

    restaurants = sorted({row["RESTAURANT_ID"] for row in rows})
    if len(restaurants) != 1:
        raise ValueError(
            "The demonstration dataset has more than one restaurant for this product: "
            + ", ".join(restaurants)
            + ". Rows were not combined."
        )

    by_day = {}
    for row in rows:
        day = row["DATE"][:10]
        if day in by_day:
            raise ValueError(f"The demonstration dataset has more than one row for {product_id} on {day}.")
        if row["UNIT"] != product["unit"]:
            raise ValueError(
                f"Dataset unit {row['UNIT']!r} does not match the model unit {product['unit']!r}."
            )
        by_day[day] = float(row["DAILY_QUANTITY_USED"])

    if request.get("forecast_start_date"):
        start = datetime.strptime(str(request["forecast_start_date"])[:10], "%Y-%m-%d").date()
    else:
        last = datetime.strptime(max(by_day), "%Y-%m-%d").date()
        start = last + timedelta(days=1)

    history = []
    missing = []
    for offset in range(28, 0, -1):
        day = start - timedelta(days=offset)
        key = day.isoformat()
        if key not in by_day:
            missing.append(key)
            continue
        history.append({"date": key, "quantity": by_day[key], "unit": product["unit"]})
    if missing:
        raise ValueError(
            "The demonstration dataset does not have 28 consecutive days before "
            f"{start.isoformat()}. First missing day: {missing[0]}. No values were padded."
        )
    return {
        "product_id": product_id,
        "history": history,
        "forecast_start_date": start.isoformat(),
        "demo_data": True,
        "source": DATASET_PATH.name,
        "restaurant_id": restaurants[0],
    }


def predict(request):
    sys.path.insert(0, str(ROOT / "src"))
    from predict_lstm import predict_demand

    return predict_demand(
        request["product_id"],
        request["history"],
        request["forecast_start_date"],
        request.get("closed_weekdays"),
    )


def main():
    sys.stdout = sys.stderr
    try:
        request = json.loads(sys.stdin.read() or "{}")
        mode = request.get("mode")
        if mode == "catalog":
            result = catalog()
        elif mode == "demo_history":
            result = demo_history(request)
        elif mode == "predict":
            result = predict(request)
        else:
            return fail(f"Unknown mode {mode!r}.", 422)
    except ValueError as exc:
        return fail(str(exc), 422)
    except Exception as exc:
        return fail(f"{exc.__class__.__name__}: {exc}", 503)
    return emit({"ok": True, "result": result}, 0)


if __name__ == "__main__":
    raise SystemExit(main())
