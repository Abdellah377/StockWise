# Integration report

The working application is `StockWise-Integrated`. The three original folders were copied and then left unchanged.

## How the pieces connect

The React app talks only to the FastAPI process on port 8000. That process owns the database and the business rules. It does not import PyTorch or XGBoost.

- A forecast starts in `LSTMAdapter`, which asks `app/ai/runtime.py` to run the V6 bridge `ai/scripts/infer_lstm_v6.py` with the PyTorch interpreter named by `LSTM_PYTHON`. The three V6 checkpoints are averaged on CPU. There is no legacy LSTM path.
- A quality estimate starts in `FreshnessAdapter` and runs `ai/scripts/infer_shelf_life.py` with the XGBoost interpreter named by `XGB_PYTHON`.
- A purchase recommendation starts in `OptimizerAdapter`. The rules are pure Python, so they run inside the API process from `ai/src/purchasing_optimizer.py`.

Each script prints one JSON object on its real standard output. Library logs are sent to standard error. If an interpreter is missing, the API returns 503 and does not fill in a number.

## Identity mapping

Backend ingredient ids are integers. Model product ids are strings such as `ING001`. They are not treated as the same value, and a product is never chosen by its position in a list.

A forecast is accepted when the ingredient name matches the model product name, ignoring case and surrounding spaces, and the units are compatible. Compatible means the same unit, or backend `unit` with model `pieces`. The quantity is not converted. `g` is not treated as `kg`, and `ml` is not treated as `L`.

If the names differ, the Forecast page can store an explicit confirmation in `backend/app/ai/product_mapping.json`. That confirmation also records both names. A later rename of the ingredient invalidates it.

The catalog keeps a product only when the V6 product list and the quality-model product list agree on the name.

## History

V6 needs the original 14 columns: contiguous daily history from `2021-01-01` through the forecast origin, every required ingredient, and real customer counts. It returns seven daily quantities plus their sum. The integration does not invent a missing day, shift dates, or use a value from the forecast period.

The application environment selects the source. In the explicit `simulation` environment, V6 reads the synthetic SIM001 dataset `ai/data/stockwise_v6_sim001_2021_2025.csv`. Forecasts are marked `demo_data: true` and `provenance.synthetic: true`; they cannot be saved and cannot drive purchasing.

In the `operational` environment, V6 reads real rows from the database. `FORECAST_STORE_ID` must name a V6 bundle store. Every product, day, unit and customer count is validated. An unknown restaurant is never renamed, missing days are never padded, and no customer count is invented. The additive `customer_counts` table is the real source for those counts. If the required history is absent, the API returns `operational_history_unavailable` with the exact missing counts and examples.

## Quality life

The lot table stores quantity and dates. It does not store freshness, intake temperature, packaging, or supplier-reported age. Those values are sent in the estimate request and are not written into new columns.

The official `expiration_date` is never replaced. A saved estimate goes to `estimated_limit_date`.

`xgboost_shelf_life.pkl` does not contain per-product historical means. The long-life fallback described in the planning notes is not implemented. The response says that a fallback is not available.

## Purchasing

The recommendation uses seven daily quantities, one stock source, optional incoming deliveries, optional supplier price and lead time, and optional safety stock. `use_lot_quantities: false` reads `Stock.quantity` only. `true` reads lot quantities only. The two totals are not added, and a difference is reported as a warning.

An official expiration can remove a lot from usable stock inside the recommendation. An estimated quality date is a warning only. Piece quantities are rounded up. Kilograms and liters stay decimal. Nothing in this path creates an order.

## What was verified by execution

From `StockWise-Integrated`, using `backend\.venv\Scripts\python.exe`:

- `pytest` of the full backend suite on the V6 branch: 74 passed, 2 skipped.
- `pytest backend/tests/test_v6_forecast.py backend/tests/test_model_inference.py`: the V6 reference forecast, determinism, catalog, operational validation and optimizer compatibility tests ran against the real three-checkpoint ensemble on CPU.
- `ai/tests/test_purchasing_optimizer.py`: 12 passed. The optimizer mathematics is unchanged.

The same workflows were then clicked through in the browser against the running API and the local SQLite file. The results are in `docs/integration_testing.md`. Stock stayed at 3 kg after the sale, the consumption record, and the lots. The forecast, quality estimate, and purchase recommendation were labeled as estimates, and the recommendation was not stored as an order.

The API virtual environment was created on this machine because the copied environment points at `C:\Users\LENOVO\AppData\Local\Programs\Python\Python310\python.exe`, which is not present. The new environment contains only the pinned API requirements and `httpx`. The conda environments were not changed.

## Known limits

- Cancellation marks the sale note. It does not delete the sale or move stock. Sales do not reduce stock when they are recorded.
- `GET /api/consommations/theoriques` still lists stored rows. The recipe calculation is `GET /api/consommations/theoriques/vente/{sale_id}`.
- There are no tables for suppliers, purchase orders, or incoming deliveries. The recommendation accepts those values on the request.
- A saved prediction stores the weekly total only. Daily values are in the generate response.
- A saved recommendation justification is shortened to the existing 255-character column.
- Repeated saves create another row. Generation itself does not save unless `save` is true, and the interface saves through the existing create endpoints instead.
- The training report is the saved evaluation file. It is not a live score.
- The interface does not call a language model. The old Gemini client and the old mock pages are still on disk and are not routed.
- The direct `esbuild` pin was removed from the integrated frontend `package.json` because it conflicted with Vite 8. The application code does not import esbuild.
