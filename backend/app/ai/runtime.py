"""Run the trained models through a configurable Python interpreter.

The portable runtime installs PyTorch and XGBoost beside FastAPI and therefore
uses the current interpreter for both models. Existing split environments can
still be selected with LSTM_PYTHON and XGB_PYTHON. The purchasing rules remain
ordinary Python and run inside the API process.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from app.ai.errors import IntegrationError
from app.core.configuration import settings

INTEGRATED_ROOT = Path(__file__).resolve().parents[3]
AI_ROOT = INTEGRATED_ROOT / "ai"
LSTM_SCRIPT = AI_ROOT / "scripts" / "infer_lstm.py"
SHELF_SCRIPT = AI_ROOT / "scripts" / "infer_shelf_life.py"


def _python(path: str, label: str) -> str:
    if not path or not Path(path).is_file():
        raise IntegrationError(
            503,
            (
                f"The {label} interpreter was not found at {path}. "
                "Set LSTM_PYTHON or XGB_PYTHON in the backend environment. "
                "No result was invented."
            ),
        )
    return path


def run_script(python: str, script: Path, payload: dict, timeout: int = 180) -> dict:
    if not script.is_file():
        raise IntegrationError(503, f"Inference script is missing: {script}")
    try:
        completed = subprocess.run(
            [python, str(script)],
            input=json.dumps(payload).encode("utf-8"),
            capture_output=True,
            timeout=timeout,
            cwd=str(AI_ROOT),
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise IntegrationError(504, f"Inference timed out after {timeout} seconds.") from exc

    text = completed.stdout.decode("utf-8", errors="replace").strip()
    if not text:
        error_text = completed.stderr.decode("utf-8", errors="replace")[-1500:]
        raise IntegrationError(503, f"Inference process returned no result. {error_text}".strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise IntegrationError(503, f"Inference process returned malformed output: {text[:500]}") from exc
    if not data.get("ok"):
        raise IntegrationError(int(data.get("status_code") or 422), data.get("error") or "Inference failed.")
    return data["result"]


_CATALOGS: dict[str, dict] = {}


def lstm_catalog() -> dict:
    if "lstm" not in _CATALOGS:
        _CATALOGS["lstm"] = run_script(
            _python(settings.lstm_python, "LSTM"),
            LSTM_SCRIPT,
            {"mode": "catalog"},
            timeout=120,
        )
    return _CATALOGS["lstm"]


def shelf_catalog() -> dict:
    if "shelf" not in _CATALOGS:
        _CATALOGS["shelf"] = run_script(
            _python(settings.xgb_python, "XGBoost"),
            SHELF_SCRIPT,
            {"mode": "catalog"},
            timeout=120,
        )
    return _CATALOGS["shelf"]


def predict_demand(payload: dict) -> dict:
    return run_script(
        _python(settings.lstm_python, "LSTM"),
        LSTM_SCRIPT,
        {"mode": "predict", **payload},
        timeout=180,
    )


def demo_history(product_id: str, forecast_start_date: str | None) -> dict:
    body = {"mode": "demo_history", "product_id": product_id}
    if forecast_start_date:
        body["forecast_start_date"] = forecast_start_date
    return run_script(_python(settings.lstm_python, "LSTM"), LSTM_SCRIPT, body, timeout=120)


def predict_shelf_life(features: dict) -> dict:
    return run_script(
        _python(settings.xgb_python, "XGBoost"),
        SHELF_SCRIPT,
        {"mode": "predict", "features": features},
        timeout=120,
    )


def run_optimizer(demand_forecast, inventory, incoming_deliveries, suppliers, config) -> dict:
    try:
        recommend_purchase = _load_optimizer()
        return recommend_purchase(demand_forecast, inventory, incoming_deliveries, suppliers, config)
    except IntegrationError:
        raise
    except ValueError as exc:
        raise IntegrationError(422, str(exc)) from exc
    except Exception as exc:
        raise IntegrationError(503, f"Purchasing optimizer failed: {exc}") from exc


def _load_optimizer():
    source = AI_ROOT / "src"
    if not source.is_dir():
        raise IntegrationError(503, "The purchasing optimizer source directory is missing.")
    source_text = str(source)
    if source_text not in sys.path:
        sys.path.insert(0, source_text)
    from purchasing_optimizer import recommend_purchase

    return recommend_purchase

