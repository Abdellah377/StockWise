"""Run the trained models through a configurable Python interpreter.

The portable runtime installs PyTorch and XGBoost beside FastAPI and therefore
uses the current interpreter for both models. Existing split environments can
still be selected with LSTM_PYTHON and XGB_PYTHON. The purchasing rules remain
ordinary Python and run inside the API process.

The demand model is V6 only (``ai/scripts/infer_lstm_v6.py``). There is no
fallback to the retired 28-day LSTM.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path

from app.ai.errors import IntegrationError
from app.core.configuration import settings

INTEGRATED_ROOT = Path(__file__).resolve().parents[3]
AI_ROOT = INTEGRATED_ROOT / "ai"
V6_SCRIPT = AI_ROOT / "scripts" / "infer_lstm_v6.py"
SHELF_SCRIPT = AI_ROOT / "scripts" / "infer_shelf_life.py"
V6_MODEL_VERSION = "lstm-demand-v6-multi-core"
# On a ~4 GB VM, serialize heavy model subprocesses instead of allowing
# unbounded concurrent PyTorch/XGBoost processes.
_V6_SLOT = threading.Semaphore(1)
_XGB_SLOT = threading.Semaphore(1)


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


def forecast_catalog() -> dict:
    """Return the V6 catalog after verifying the model identity and ensemble."""
    if "forecast" not in _CATALOGS:
        with _V6_SLOT:
            candidate = run_script(
                _python(settings.lstm_python, "V6 LSTM"),
                V6_SCRIPT,
                {"mode": "catalog"},
                timeout=120,
            )
        if candidate.get("model_version") != V6_MODEL_VERSION:
            raise IntegrationError(
                503,
                "The demand model is not the V6 ensemble "
                f"({candidate.get('model_version')!r}). No forecast was produced.",
            )
        if not candidate.get("products"):
            raise IntegrationError(503, "The V6 catalog did not report any products.")
        _CATALOGS["forecast"] = candidate
    return _CATALOGS["forecast"]


def shelf_catalog() -> dict:
    if "shelf" not in _CATALOGS:
        with _XGB_SLOT:
            _CATALOGS["shelf"] = run_script(
                _python(settings.xgb_python, "XGBoost"),
                SHELF_SCRIPT,
                {"mode": "catalog"},
                timeout=120,
            )
    return _CATALOGS["shelf"]


def predict_demand(payload: dict) -> dict:
    """Run the V6 ensemble. ``payload`` must state its source and history."""
    with _V6_SLOT:
        return run_script(
            _python(settings.lstm_python, "V6 LSTM"),
            V6_SCRIPT,
            {"mode": "predict", **payload},
            timeout=240,
        )


def predict_demand_batch(payload: dict) -> dict:
    """Run V6 once and return every product of the store (41 for SIM001)."""
    with _V6_SLOT:
        return run_script(
            _python(settings.lstm_python, "V6 LSTM"),
            V6_SCRIPT,
            {"mode": "predict_all", **payload},
            timeout=240,
        )


def predict_shelf_life(features: dict) -> dict:
    with _XGB_SLOT:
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
