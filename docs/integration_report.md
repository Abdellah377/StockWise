# Integration report

The working application is `StockWise-Integrated`. The three original folders were copied and then left unchanged.

## How the pieces connect

The React app talks only to the FastAPI process on port 8000. That process owns the database and the business rules. It does not import PyTorch or XGBoost.

- A forecast starts in `LSTMAdapter`, which asks `app/ai/runtime.py` to run `ai/scripts/infer_lstm.py` with the PyTorch interpreter named by `LSTM_PYTHON`.
- A quality estimate starts in `FreshnessAdapter` and runs `ai/scripts/infer_shelf_life.py` with the XGBoost interpreter named by `XGB_PYTHON`.
- A purchase recommendation starts in `OptimizerAdapter`. The rules are pure Python, so they run inside the API process from `ai/src/purchasing_optimizer.py`.

Each script prints one JSON object on its real standard output. Library logs are sent to standard error. If an interpreter is missing, the API returns 503 and does not fill in a number.

## Identity mapping

Backend ingredient ids are integers. Model product ids are strings such as `ING001`. They are not treated as the same value, and a product is never chosen by its position in a list.

A forecast is accepted when the ingredient name matches the model product name, ignoring case and surrounding spaces, and the units are compatible. Compatible means the same unit, or backend `unit` with model `pieces`. The quantity is not converted. `g` is not treated as `kg`, and `ml` is not treated as `L`.

If the names differ, the Forecast page can store an explicit confirmation in `backend/app/ai/product_mapping.json`. That confirmation also records both names. A later rename of the ingredient invalidates it.

The catalog keeps a product only when the LSTM product list and the quality-model product list agree on the name.

## History

The LSTM needs 28 chronological daily quantities and then returns seven daily quantities plus their sum. The integration does not invent a missing day and does not use a value from the forecast period.

Recorded consumption is used only when each of those 28 days has one single-day real quantity. The demonstration path reads 28 consecutive days from `ai/data/StockWise_LSTM_14_Columns_2022_2025.csv` for one restaurant and labels the result as demonstration data. A demonstration result cannot be saved as an operational prediction.

## Quality life

The lot table stores quantity and dates. It does not store freshness, intake temperature, packaging, or supplier-reported age. Those values are sent in the estimate request and are not written into new columns.

The official `expiration_date` is never replaced. A saved estimate goes to `estimated_limit_date`.

`xgboost_shelf_life.pkl` does not contain per-product historical means. The long-life fallback described in the planning notes is not implemented. The response says that a fallback is not available.

## Purchasing

The recommendation uses seven daily quantities, one stock source, optional incoming deliveries, optional supplier price and lead time, and optional safety stock. `use_lot_quantities: false` reads `Stock.quantity` only. `true` reads lot quantities only. The two totals are not added, and a difference is reported as a warning.

An official expiration can remove a lot from usable stock inside the recommendation. An estimated quality date is a warning only. Piece quantities are rounded up. Kilograms and liters stay decimal. Nothing in this path creates an order.

## What was verified by execution

From `StockWise-Integrated`, using `backend\.venv\Scripts\python.exe`:

- `pytest` of the existing suite plus the integration fixes: 28 passed.
- `pytest backend/tests/test_model_inference.py`: 1 passed in 11.46 seconds. That test created a Tomato ingredient mapped to `ING001`, generated a labeled demonstration forecast, checked that the weekly total equals the seven daily values, estimated quality for a lot with packaging `cardboard`, confirmed the official expiration stayed `2026-12-01`, and generated a recommendation with `order_created: false`.
- `ai/tests/test_purchasing_optimizer.py`: 11 tests, OK.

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
