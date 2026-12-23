"""StockWise V6 LSTM inference bridge (JSON stdin/stdout).

V6 is the only demand-forecasting model in StockWise. This bridge exposes the
unmodified V6 bundle (three-checkpoint CPU ensemble) and accepts exactly two
explicit history sources:

* ``simulation`` - the synthetic SIM001 dataset shipped with V6. It is used
  only when the application explicitly runs in the simulation environment.
  It never accepts or mixes supplied operational history.
* ``operational`` - the caller supplies the original 14 columns as JSON rows.
  The V6 preprocessing validates the store, the contiguous calendar history
  from the bundle ``fit_start`` through the forecast origin, every required
  product and the real customer counts. Nothing is padded or invented.

Both paths return the same stable forecast structure, including provenance.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "models" / "lstm_v6"
DATASET = ROOT / "data" / "stockwise_v6_sim001_2021_2025.csv"
SIMULATION_STORE = "SIM001"
VERSION = "lstm-demand-v6-multi-core"
HORIZON = 7

# Support invocation from ai/scripts and from the backend subprocess.
sys.path.insert(0, str(ROOT))


def _load_metadata():
    import pandas as pd
    from V6.data import EXPECTED_COLUMNS

    cfg = json.loads((BUNDLE / "config.json").read_text(encoding="utf-8"))
    scalers = json.loads((BUNDLE / "scalers.json").read_text(encoding="utf-8"))
    checkpoints = cfg.get("ensemble_checkpoints", [])
    if len(checkpoints) != 3 or len(set(checkpoints)) != 3:
        raise ValueError("Expected the three V6 ensemble checkpoints.")
    for name in checkpoints:
        if not (BUNDLE / name).is_file():
            raise FileNotFoundError(f"Missing V6 checkpoint: {name}")
    if cfg.get("dataset") != "multi" or cfg.get("mode", "core") != "core":
        raise ValueError("The configured bundle is not the V6 multi_core bundle.")
    frame = pd.read_csv(DATASET)
    if list(frame.columns) != EXPECTED_COLUMNS:
        raise ValueError("The simulation CSV must contain the original 14 columns, in order.")
    if set(frame["RESTAURANT_ID"].astype(str)) != {SIMULATION_STORE}:
        raise ValueError("The simulation CSV must contain only SIM001.")
    if frame.duplicated(["DATE", "PRODUCT_ID"]).any():
        raise ValueError("Duplicate simulation product/day rows.")
    if sorted(frame["PRODUCT_ID"].astype(str).unique()) != sorted(scalers["product_ids"]):
        raise ValueError("Simulation products do not match the V6 bundle.")
    identity = frame[["PRODUCT_ID", "PRODUCT_NAME", "CATEGORY", "UNIT"]].drop_duplicates()
    if identity["PRODUCT_ID"].duplicated().any():
        raise ValueError("Conflicting V6 product names, categories or units.")
    products = {
        row.PRODUCT_ID: {
            "ai_product_id": row.PRODUCT_ID,
            "name": row.PRODUCT_NAME,
            "category": row.CATEGORY,
            "unit": row.UNIT,
        }
        for row in identity.itertuples(index=False)
    }
    return cfg, scalers, frame, products


def _simulation_bounds(scalers, frame):
    first = date.fromisoformat(str(frame["DATE"].min()))
    last = date.fromisoformat(str(frame["DATE"].max()))
    fit_end = date.fromisoformat(scalers["fit_end"])
    earliest = max(
        fit_end + timedelta(days=1),
        first + timedelta(days=int(scalers["lookback"]) + int(scalers["min_origin_extra"])),
    )
    return {
        "source": DATASET.name,
        "store": SIMULATION_STORE,
        "first_date": first.isoformat(),
        "last_date": last.isoformat(),
        "first_forecast_start_date": earliest.isoformat(),
        "last_forecast_start_date": (last + timedelta(days=1)).isoformat(),
        "restaurant_ids": [SIMULATION_STORE],
        "label": "Synthetic demonstration history for SIM001; not operational consumption.",
    }


def _catalog_payload(cfg, scalers, frame, products):
    return {
        "model_version": VERSION,
        "model_family": cfg.get("family"),
        "lookback": int(cfg["lookback"]),
        "horizon": HORIZON,
        "fit_start": scalers["fit_start"],
        "fit_end": scalers["fit_end"],
        "closed_weekdays": [int(scalers["stores"][SIMULATION_STORE]["closure_dow"])],
        "store_ids": sorted(scalers["stores"]),
        "minimum_history_days": int(cfg["lookback"]) + int(scalers["min_origin_extra"]),
        "synthetic_training_data": bool(scalers.get("synthetic", False)),
        "products": [products[pid] for pid in sorted(products)],
        "simulation": _simulation_bounds(scalers, frame),
        "operational": {
            "bundle_stores": sorted(scalers["stores"]),
            "requires_customer_counts": True,
            "requires_full_calendar_history": True,
            "label": (
                "Operational V6 inference needs the original 14 columns for every "
                "required product and calendar day from fit_start through the origin."
            ),
        },
    }


def _check_product(product_id, products):
    pid = str(product_id or "").strip()
    if pid not in products:
        raise ValueError(f"Unknown V6 product id {pid!r}.")
    return pid, products[pid]


def _check_closures(request, scalers, store):
    """The learned fixed closure weekday is part of the trained contract."""
    requested = request.get("closed_weekdays")
    if requested is None:
        return
    names = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
             "friday": 4, "saturday": 5, "sunday": 6}
    try:
        days = {
            names[item.strip().lower()] if isinstance(item, str) else int(item)
            for item in requested
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Invalid closure schedule.") from exc
    learned = {int(scalers["stores"][store]["closure_dow"])}
    if days != learned:
        raise ValueError(
            "V6 uses the closure weekday learned during training for this bundle; "
            "the closure schedule cannot be overridden."
        )


def _parse_start_date(raw) -> date:
    try:
        return date.fromisoformat(str(raw))
    except ValueError as exc:
        raise ValueError(
            f"Could not parse forecast_start_date: {raw!r}. Use YYYY-MM-DD."
        ) from exc


def _select_start(request, scalers, frame, source):
    raw = request.get("forecast_start_date")
    if source == "simulation":
        bounds = _simulation_bounds(scalers, frame)
        default = bounds["last_forecast_start_date"]
        start = _parse_start_date(raw) if raw else date.fromisoformat(default)
        first = date.fromisoformat(bounds["first_forecast_start_date"])
        last = date.fromisoformat(bounds["last_forecast_start_date"])
        if not first <= start <= last:
            raise ValueError(
                f"V6 simulation forecast start must be between {first} and {last}. "
                "Missing observations are never invented."
            )
        return start
    if not raw:
        raise ValueError("forecast_start_date is required for operational V6 forecasts.")
    return _parse_start_date(raw)


def _operational_frame(rows):
    import pandas as pd
    from V6.data import EXPECTED_COLUMNS

    if not isinstance(rows, list) or not rows:
        raise ValueError(
            "Operational V6 inference requires the original 14-column history "
            "rows. The backend validates the operational database first."
        )
    try:
        frame = pd.DataFrame(rows, columns=EXPECTED_COLUMNS)
    except (TypeError, ValueError) as exc:
        raise ValueError("Operational history must be a list of 14-column objects.") from exc
    return frame


def _forecast_all(source, request, cfg, scalers, frame, products):
    """Run V6 once and return every product of the store.

    V6 already computes all products in one pass; returning the batch avoids
    reloading the model once per ingredient.
    """
    start = _select_start(request, scalers, frame, source)
    origin = start - timedelta(days=1)

    if source == "simulation":
        if request.get("history") is not None:
            raise ValueError(
                "The simulation source does not accept supplied history and never "
                "mixes synthetic and operational records."
            )
        store = str(request.get("store") or SIMULATION_STORE)
        history = frame
        dataset = DATASET.name
        synthetic = True
    else:
        store = str(request.get("store") or "").strip()
        if not store:
            raise ValueError("Operational V6 inference requires the restaurant store identity.")
        history = _operational_frame(request.get("history"))
        dataset = "operational_records"
        synthetic = False

    if store not in scalers["stores"]:
        raise ValueError(
            f"Store {store!r} is not part of the V6 bundle. Supported stores: "
            f"{sorted(scalers['stores'])}. An unknown restaurant is never renamed."
        )
    _check_closures(request, scalers, store)

    from V6.predict import forecast_7_days
    import torch

    forecasts = forecast_7_days(BUNDLE, history, origin, store, device=torch.device("cpu"))
    expected = [(start + timedelta(days=offset)).isoformat() for offset in range(HORIZON)]
    closed = [int(scalers["stores"][store]["closure_dow"])]
    items = []
    for pid, product in sorted(products.items()):
        rows = forecasts.loc[forecasts["PRODUCT_ID"] == pid].sort_values("DATE")
        if list(rows["DATE"]) != expected:
            raise ValueError("V6 did not return exactly the seven consecutive forecast dates.")
        quantities = [float(value) for value in rows["FORECAST_QUANTITY_USED"]]
        if any(not math.isfinite(value) or value < 0 for value in quantities):
            raise ValueError("V6 returned an invalid forecast quantity.")
        milli = [int(round(value * 1000)) for value in quantities]
        items.append(
            {
                "product_id": pid,
                "product_name": product["name"],
                "category": product["category"],
                "unit": product["unit"],
                "forecast_start_date": start.isoformat(),
                "forecast_origin": origin.isoformat(),
                "daily_predictions": [
                    {"date": day, "quantity": value / 1000}
                    for day, value in zip(expected, milli)
                ],
                "weekly_total": sum(milli) / 1000,
            }
        )

    return {
        "model_version": VERSION,
        "restaurant_id": store,
        "lookback": int(cfg["lookback"]),
        "horizon": HORIZON,
        "closed_weekdays": closed,
        "demo_data": synthetic,
        "forecast_start_date": start.isoformat(),
        "forecast_origin": origin.isoformat(),
        "data_provenance": {
            "source": source,
            "synthetic": synthetic,
            "store": store,
            "dataset": dataset,
            "forecast_origin": origin.isoformat(),
            "label": (
                "Synthetic SIM001 demonstration history; not operational consumption."
                if synthetic
                else "Operational restaurant history validated from recorded database observations."
            ),
        },
        "products": items,
    }


def _forecast(source, request, cfg, scalers, frame, products):
    pid, _product = _check_product(request.get("product_id"), products)
    batch = _forecast_all(source, request, cfg, scalers, frame, products)
    item = next(row for row in batch["products"] if row["product_id"] == pid)
    return {
        **item,
        "model_version": batch["model_version"],
        "restaurant_id": batch["restaurant_id"],
        "lookback": batch["lookback"],
        "horizon": batch["horizon"],
        "closed_weekdays": batch["closed_weekdays"],
        "demo_data": batch["demo_data"],
        "data_provenance": batch["data_provenance"],
    }


def main() -> int:
    sys.stdout = sys.stderr
    try:
        request = json.loads(sys.stdin.read() or "{}")
        if not isinstance(request, dict):
            raise ValueError("Request must be a JSON object.")
        mode = request.get("mode")
        cfg, scalers, frame, products = _load_metadata()
        if mode == "catalog":
            result = _catalog_payload(cfg, scalers, frame, products)
        elif mode == "predict":
            source = request.get("source")
            if source not in {"simulation", "operational"}:
                raise ValueError("V6 predict requires an explicit source: simulation or operational.")
            result = _forecast(source, request, cfg, scalers, frame, products)
        elif mode == "predict_all":
            source = request.get("source")
            if source not in {"simulation", "operational"}:
                raise ValueError("V6 predict_all requires an explicit source: simulation or operational.")
            result = _forecast_all(source, request, cfg, scalers, frame, products)
        else:
            raise ValueError("V6 bridge supports catalog, predict and predict_all only.")
        payload = {"ok": True, "result": result}
        status = 0
    except ValueError as exc:
        payload = {"ok": False, "error": str(exc), "status_code": 422}
        status = 1
    except Exception as exc:  # pragma: no cover - defensive boundary
        payload = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "status_code": 503}
        status = 1
    sys.__stdout__.write(json.dumps(payload, allow_nan=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
