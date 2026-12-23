# V6 demand-model migration

This document records the completed migration of StockWise demand forecasting to
the V6 LSTM ensemble. V6 is the only demand model in every environment.

## Final architecture

```text
React (ForecastPage)
        │  POST /api/predictions/generate
        ▼
FastAPI PredictionService
        │
        ▼
app/ai/integration.py ── identity/unit/date validation
        │                 chooses the environment's history source
        ▼
app/ai/adapters/lstm_adapter.py
        │
        ▼
app/ai/runtime.py ── subprocess, JSON stdin/stdout (LSTM_PYTHON)
        │
        ▼
ai/scripts/infer_lstm_v6.py
        │  loads the unmodified V6 bundle
        ▼
ai/V6/data.py + ai/V6/model.py + ai/V6/predict.py
        │  three checkpoints averaged on CPU
        ▼
ai/models/lstm_v6/{checkpoint_best_s42,s43,s44}.pt
```

The purchasing optimizer (`ai/src/purchasing_optimizer.py`) is unchanged. It
still receives the same validated seven-day demand object:
`product_id`, `product_name`, `unit`, `category`, `daily_predictions`.

XGBoost quality life (`ai/models/xgboost_shelf_life.pkl`) is unchanged.

## The two environments

The application environment decides where V6 history comes from. There is no
user-facing model or history-source selector.

| Setting | Behaviour |
| --- | --- |
| `FORECAST_DATA_SOURCE=simulation` | V6 reads the synthetic SIM001 dataset `ai/data/stockwise_v6_sim001_2021_2025.csv`. The forecast is marked `demo_data: true` and `provenance.synthetic: true`. It cannot be saved and cannot drive purchasing. |
| `FORECAST_DATA_SOURCE=operational` | V6 reads real database observations for `FORECAST_STORE_ID`. Every required product, day, customer count and unit is validated. |

`FORECAST_STORE_ID` must be one of the V6 bundle stores (`SIM001`–`SIM010`). An
unknown restaurant is never renamed to SIM001.

## Operational data audit (local database)

The local operational SQLite database (`backend/stockwise_integrated.db`) was
inspected before changing code:

- 41 ingredients with names and units that match the V6 catalog (`unit` ↔
  `pieces` is the only alias).
- 1,722 consumption rows, one single-day row per ingredient, covering only
  2026-10-15 to 2026-11-25 (42 days).
- No customer-count column or table existed anywhere in the schema.
- The root `stockwise_integrated.db` is empty.

V6 requires **every calendar day from 2021-01-01 through the forecast origin**
(1,826 days for a 2026 forecast) plus a real customer count per store per day.
The operational database therefore cannot produce an operational V6 forecast
today. The API reports this explicitly:

```json
{
  "code": "operational_history_unavailable",
  "required": {
    "fit_start": "2021-01-01",
    "forecast_origin": "2025-12-31",
    "calendar_days": 1826,
    "products": 41,
    "customer_counts": true
  },
  "issues": [
    {"code": "missing_consumption_history", "missing_count": 74866, "...": "..."},
    {"code": "missing_customer_counts", "missing_count": 1826, "...": "..."}
  ]
}
```

Nothing is padded, shifted, renamed or invented.

### Making operational V6 forecasting possible

A real restaurant needs, at minimum:

1. One single-day consumption record per ingredient per day over the whole
   history window.
2. Real daily customer counts in the additive `customer_counts` table.
3. A V6 store identity. A restaurant outside the ten V6 training stores cannot
   reuse the SIM001 scalers: it needs retraining or calibration with its own
   history before operational use.

The migration adds `customer_counts` through Alembic
`20261223_0002_customer_counts`. It is additive and reversible and seeds no
values. Until a real data source populates it, operational forecasts are
refused.

## API contract

`POST /api/predictions/generate`

```json
{
  "ingredient_id": 1,
  "ai_product_id": "ING001",
  "forecast_start_date": "2026-01-01",
  "save": false
}
```

- `forecast_start_date` is optional only in simulation (defaults to the latest
  supported origin, 2026-01-01) and required in operational mode.
- `save` is allowed only for operational forecasts.
- There is no `history`, `history_source` or manual 28-day input.

Stable response fields: `product_id`, `product_name`, `unit`,
`forecast_start_date`, seven `daily_predictions`, `weekly_total`,
`model_version` (`lstm-demand-v6-multi-core`), and `data_provenance`.

`GET /api/predictions/catalog` reports the 41 products, lookback 14, horizon 7,
the learned Tuesday closure, the active environment, the simulation bounds and
the operational store requirements.

## Verified reference forecast

Product ING001 (Tomato), forecast start 2026-01-01, unit kg:

| Date | Quantity |
| --- | --- |
| 2026-01-01 | 7.721 |
| 2026-01-02 | 8.948 |
| 2026-01-03 | 9.928 |
| 2026-01-04 | 9.187 |
| 2026-01-05 | 6.714 |
| 2026-01-06 | 0.000 (Tuesday closure) |
| 2026-01-07 | 6.678 |

Weekly total: **49.176 kg**. Reproduced through the FastAPI runtime and asserted
by `backend/tests/test_v6_forecast.py`.

## Files changed

Modified:

- `backend/app/ai/runtime.py`
- `backend/app/ai/adapters/lstm_adapter.py`
- `backend/app/ai/integration.py`
- `backend/app/ai/assistant/agent.py`
- `backend/app/ai/assistant/tools.py`
- `backend/app/services/prediction_service.py`
- `backend/app/schemas/ai_schema.py`
- `backend/app/core/configuration.py`
- `backend/app/models/__init__.py`
- `backend/tests/conftest.py`
- `backend/tests/test_model_inference.py`
- `backend/tests/integration/test_mysql_runtime.py`
- `frontend/src/pages/ForecastPage.jsx`
- `README.md`, `docs/api_contracts.md`, `docs/integration_report.md`

Created:

- `ai/scripts/infer_lstm_v6.py` (rewritten as the single V6 bridge)
- `ai/V6/` and `ai/models/lstm_v6/` (V6 source and ensemble assets)
- `backend/app/models/customer_count.py`
- `backend/alembic/versions/20261223_0002_customer_counts.py`
- `backend/tests/test_v6_forecast.py`
- `docs/v6_migration.md`

Deleted (legacy 28-day LSTM only):

- `ai/scripts/infer_lstm.py`
- `ai/src/lstm_model.py`
- `ai/src/predict_lstm.py`
- `ai/src/train_lstm.py`
- `ai/models/lstm_model.pth`
- `ai/models/lstm_preprocessing.pkl`

Kept deliberately: `ai/data/StockWise_LSTM_14_Columns_2022_2025.csv`, because
`ai/V6/data.py` still declares it as an alternate evaluation dataset. It is not
an active inference dependency. Saved prediction rows keep their historical
`model_version` values.

## Commands and results

```text
backend\.venv\Scripts\python.exe -m pytest
  → 74 passed, 2 skipped

backend\.venv\Scripts\python.exe -m pytest ai\tests -q
  → 12 passed

cd frontend; npm test
  → 3 passed

cd frontend; VITE_API_BASE_URL=https://stockwise.example.com npm run build
  → built successfully

alembic upgrade head / downgrade 20261215_0001 / upgrade head
  → customer_counts created, dropped, recreated
```

Local smoke test (simulation): health, catalog, model-product, reference
forecast, save blocked, purchasing blocked. Operational smoke test: explicit
`operational_history_unavailable` with 74,866 missing consumption rows and 1,826
missing customer counts.

### Stale-process incident and root cause

A running API reported the retired message *"Supply the previous 28 daily
quantities in chronological order. Missing days are not padded."* The string no
longer exists in the repository or in the generated OpenAPI schema. The cause was
an old `uvicorn` process started at 11:12, before the migration edits, that kept
serving its pre-migration code in memory. Its catalog still reported
`lookback: 28`, `lstm-demand-v1` and `demo_lstm_available`.

The process was stopped and the API restarted from this repository and its
`backend/.env` simulation configuration. After the restart:

- `forecast_data_source=simulation`, `lookback=14`,
  `model_version=lstm-demand-v6-multi-core`, 41 products.
- Default forecast start `2026-01-01`; supported range `2024-01-01` to
  `2026-01-01`; out-of-range dates return 422.
- `PredictionGenerateRequest` exposes only `ingredient_id`, `ai_product_id`,
  `forecast_start_date`, `save`, `service_id` — no `history` or
  `history_source`.
- All 41 ingredients returned seven non-negative days with consistent weekly
  totals; Tomato returned 49.176 kg.
- The Vite dev server serves the new `ForecastPage.jsx` (no history-source
  selector).
- Assistant tool `get_demand_forecast` returned the synthetic forecast and
  labelled it non-operational; `generate_purchase_recommendation` was refused in
  simulation with the synthetic-data message.

If an old API window is still open, close it and run `lunch.bat` again, or stop
the process listening on port 8000, so the migrated code is loaded.

## Docker and Azure readiness

- `torch` (CPU), `pandas`, `numpy` and `xgboost` are already in
  `backend/requirements-container.txt`; the new bridge uses the same stack.
- The three checkpoints are 160 KB each and the simulation CSV is 6.5 MB, so the
  image remains small. Inference runs on CPU.
- The Dockerfile already copies `ai/`, which includes `ai/V6`,
  `ai/models/lstm_v6`, `ai/scripts/infer_lstm_v6.py` and the simulation data.
- The container has no operational customer-count history, so it must run either
  with `FORECAST_DATA_SOURCE=simulation` (explicitly labelled) or with a real
  data feed. Do not claim operational readiness until that feed exists.
- The frontend production build requires an HTTPS `VITE_API_BASE_URL`; the build
  succeeds with a valid HTTPS value.

## Local launch

```text
# terminal 1
cd backend
.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# terminal 2
cd frontend
npm run dev
```

Set `FORECAST_DATA_SOURCE=simulation` in `backend/.env` for the synthetic local
demonstration, or `operational` with a real `FORECAST_STORE_ID` and complete
history.

## Rollback

All changes are local to the `experiment/lstm-improvement` branch. The deleted
files remain in Git history, so `git checkout <commit> -- <path>` restores the
legacy model if a rollback is ever required.
