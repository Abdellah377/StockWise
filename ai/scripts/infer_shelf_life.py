"""Stdin/stdout boundary for the saved quality-life model. The model file is not modified."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def emit(payload, status):
    sys.__stdout__.write(json.dumps(payload))
    return status


def fail(message, status_code):
    return emit({"ok": False, "error": message, "status_code": status_code}, 1)


def artifact():
    import numpy  # noqa: F401
    import sklearn  # noqa: F401
    import xgboost  # noqa: F401

    sys.path.insert(0, str(ROOT / "src"))
    from predict_shelf_life import load_artifact

    return load_artifact()


def catalog():
    saved = artifact()
    products = []
    for product_id in saved["product_ids"]:
        item = saved["products"][product_id]
        products.append(
            {
                "ai_product_id": product_id,
                "name": item["name"],
                "category": item["category"],
            }
        )
    packaging = []
    for name, values in zip(saved["categorical_features"], saved["encoder"].categories_):
        if name == "PACKAGING_TYPE":
            packaging = [str(value) for value in values]
    saved_keys = set(saved.keys())
    return {
        "model_version": saved["model_version"],
        "optional_features": list(saved["optional_features"]),
        "products": products,
        "packaging_types": packaging,
        "historical_mean_baseline_saved": bool(saved_keys & {"baseline_means", "historical_means", "product_means"}),
    }


def predict(request):
    sys.path.insert(0, str(ROOT / "src"))
    import numpy  # noqa: F401
    import sklearn  # noqa: F401
    import xgboost  # noqa: F401
    from predict_shelf_life import predict_remaining_shelf_life

    return predict_remaining_shelf_life(request["features"])


def main():
    sys.stdout = sys.stderr
    try:
        request = json.loads(sys.stdin.read() or "{}")
        mode = request.get("mode")
        if mode == "catalog":
            result = catalog()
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
