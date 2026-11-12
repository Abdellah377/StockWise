"""Load the saved LSTM and forecast the next 7 days for one ingredient."""

from pathlib import Path

import numpy as np
import pandas as pd
import torch

from lstm_model import HORIZON, LOOKBACK, DemandLSTM


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "lstm_model.pth"
PREPROCESS_PATH = ROOT / "models" / "lstm_preprocessing.pkl"

# Monday = 0, matching pandas and the dataset DAY_OF_WEEK column.
DAY_NAMES = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def load_artifacts(model_path=MODEL_PATH, preprocess_path=PREPROCESS_PATH, device=None):
    """Load weights and the training-time scalers. The CSV is not required."""
    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    import pickle

    with open(preprocess_path, "rb") as handle:
        prep = pickle.load(handle)

    checkpoint = torch.load(model_path, map_location=device, weights_only=False)
    config = checkpoint["model_config"]
    model = DemandLSTM(
        n_ingredients=config["n_ingredients"],
        hidden_size=config["hidden_size"],
        embed_size=config["embed_size"],
        horizon=config["horizon"],
        use_calendar=config["use_calendar"],
    )
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device)
    model.eval()
    return model, prep, device


def normalize_closed_weekdays(closed_weekdays):
    """Accept weekday numbers or English names. Monday is 0."""
    if closed_weekdays is None:
        return None
    normalized = []
    for day in closed_weekdays:
        if isinstance(day, str):
            key = day.strip().lower()
            if key not in DAY_NAMES:
                raise ValueError(f"Unknown weekday: {day}")
            normalized.append(DAY_NAMES[key])
        else:
            index = int(day)
            if index < 0 or index > 6:
                raise ValueError(f"Weekday index must be 0 (Monday) through 6 (Sunday), got {index}")
            normalized.append(index)
    return sorted(set(normalized))


def apply_nonnegative_and_closures(predictions, origin_dates, closed_weekdays):
    """predictions: (n_forecasts, 7) in original units. Closure days become exact zeros."""
    output = np.maximum(np.asarray(predictions, dtype=np.float64), 0.0)
    closed = normalize_closed_weekdays(closed_weekdays) or []
    if not closed:
        return output

    origins = pd.to_datetime(origin_dates)
    closed_set = set(closed)
    for horizon in range(output.shape[1]):
        forecast_days = origins + pd.to_timedelta(horizon, unit="D")
        is_closed = np.asarray(forecast_days.dayofweek.isin(closed_set))
        output[is_closed, horizon] = 0.0
    return output


def _history_to_array(history, expected_unit):
    """Accept 28 numbers, or dicts that also carry the unit for an explicit check."""
    if len(history) != LOOKBACK:
        raise ValueError(f"history must contain the previous {LOOKBACK} daily quantities.")

    values = []
    for step, item in enumerate(history, start=1):
        if isinstance(item, dict):
            unit = item.get("unit")
            if unit is not None and unit != expected_unit:
                raise ValueError(
                    f"History step {step} uses unit {unit!r}, but {expected_unit!r} is required."
                )
            quantity = item["quantity"]
        else:
            quantity = item
        value = float(quantity)
        if not np.isfinite(value):
            raise ValueError(f"History step {step} is not a finite number.")
        if value < 0:
            raise ValueError(f"History step {step} is negative. Consumption cannot be negative.")
        values.append(value)
    return np.asarray(values, dtype=np.float32)


def _round_quantities(raw_quantities):
    """Round each day to 3 decimals, then make the weekly total their exact sum."""
    millis = [int(round(float(quantity) * 1000)) for quantity in raw_quantities]
    daily = [millis_value / 1000 for millis_value in millis]
    weekly = sum(millis) / 1000
    return daily, weekly


def predict_demand(product_id, history, forecast_start_date, closed_weekdays=None):
    """Forecast 7 daily quantities in the ingredient's own unit.

    history is the previous 28 days in chronological order, already expressed
    in that ingredient's unit (kg, L, or pieces). It must end the day before
    forecast_start_date.

    closed_weekdays=None uses the schedule saved with the model.
    Pass a list such as [1] or ["tuesday"] to override it for another restaurant.
    An empty list turns closure handling off.

    weekly_total is the sum of the seven returned daily quantities.
    """
    model, prep, device = load_artifacts()
    product_id = str(product_id).strip()
    if product_id not in prep["products"]:
        known = ", ".join(prep["product_ids"])
        raise ValueError(f"Unknown product_id {product_id!r}. Known ids: {known}")

    product = prep["products"][product_id]
    history_values = _history_to_array(history, product["unit"])
    start = pd.Timestamp(forecast_start_date)
    if pd.isna(start):
        raise ValueError(f"Could not parse forecast_start_date: {forecast_start_date!r}")
    start = start.normalize()

    if closed_weekdays is None:
        closed_weekdays = prep["closed_weekdays"]
    else:
        closed_weekdays = normalize_closed_weekdays(closed_weekdays)

    mean = product["mean"]
    std = product["std"]
    scaled = (history_values - mean) / std

    ingredient_idx = np.asarray([product["index"]], dtype=np.int64)
    horizon_dow = np.asarray([(start + pd.Timedelta(days=step)).dayofweek for step in range(HORIZON)])

    with torch.no_grad():
        consumption = torch.from_numpy(scaled).view(1, LOOKBACK, 1).to(device)
        ingredient = torch.from_numpy(ingredient_idx).to(device)
        dow = torch.from_numpy(horizon_dow).view(1, HORIZON).to(device)
        scaled_pred = model(consumption, ingredient, dow if model.use_calendar else None)
        scaled_pred = scaled_pred.cpu().numpy()[0]

    raw = scaled_pred * std + mean
    dates = [start + pd.Timedelta(days=step) for step in range(HORIZON)]
    adjusted = apply_nonnegative_and_closures(raw.reshape(1, HORIZON), [start], closed_weekdays)[0]
    daily, weekly_total = _round_quantities(adjusted)

    return {
        "product_id": product_id,
        "product_name": product["name"],
        "unit": product["unit"],
        "forecast_start_date": start.strftime("%Y-%m-%d"),
        "daily_predictions": [
            {"date": day.strftime("%Y-%m-%d"), "quantity": quantity}
            for day, quantity in zip(dates, daily)
        ],
        "weekly_total": weekly_total,
        "model_version": prep["model_version"],
    }
