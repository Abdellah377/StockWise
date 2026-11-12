# Backend changes

Every change below is in `StockWise-Integrated/backend` only. `Backend-Original` was not edited.

The teammate's route names, tables, and CRUD contracts stay in place. The items marked **contract** change a response or a validation rule that an existing client could notice.

## Configuration and database

| File | Why |
| --- | --- |
| `app/core/configuration.py` | Reads `backend/.env`, then the integrated root `.env`. The default database is `sqlite:///./stockwise_integrated.db` so this copy does not open the teammate's MySQL database. `LSTM_PYTHON` and `XGB_PYTHON` select the two existing interpreters. |
| `app/database.py` | SQLite connections use `check_same_thread=False`, which the test client and the API both need. MySQL behavior is unchanged. |
| `.env.example` | Documents the local SQLite URL and the two interpreter paths. No password is stored. |
| `requirements.txt` | Adds `httpx==0.28.1`, which the existing tests need for `TestClient`. PyTorch and XGBoost are not added. |

## Verified fixes

| File | Why | Contract |
| --- | --- | --- |
| `app/api/routes/lot_routes.py` | `GET /proches-expiration` and `GET /expires` were registered after `GET /{lot_id}`, so FastAPI treated those words as lot ids and returned 422. Static routes now come first. | Path behavior. The response models are unchanged. |
| `app/repositories/lot_repository.py` | `expiring_soon` returned every lot that had a date. It now returns lots whose official expiration is today through the next 7 days. | The list is smaller and matches the route name. |
| `app/api/routes/vente_routes.py` | `GET /periode` was registered after `GET /{sale_id}`. It now comes first. | Path behavior. |
| `app/repositories/stock_repository.py` | Low stock compared quantity with zero and ignored `min_threshold`. It now joins the ingredient and uses `quantity <= min_threshold`. | Query result. |
| `app/services/inventory_service.py` | The first stock entry saved a movement with `stock_id` empty, because the stock row did not exist yet. The movement now uses the id returned by `save_stock`. Low stock also includes an ingredient that has a positive threshold and no stock row, reported with quantity 0. | Movement rows gain the stock id. `GET /api/stocks/faibles` returns dictionaries with name, quantity, threshold, unit, and `stock_record`, not ORM objects. |
| `app/services/ingredient_service.py` | Creating "Tomato" was rejected when "Tomato paste" already existed, because the duplicate check used a substring search. Create now compares the full name, ignoring case. Search still uses the existing substring query. | Create accepts a name that is only a substring of another name. |

## Analytics

| File | Why | Contract |
| --- | --- | --- |
| `app/services/analytics_service.py` | Several routes returned the same consumption list, and quantities in different units were added into one total. | **Yes.** `GET /api/analytics/dashboard` returns `consumption_by_unit`, `low_stock`, `lots_expiring`, and a note. It no longer returns `total_consumption`. Grouped consumption and gaps are keyed by unit as well as by service or ingredient. Stock rows include the ingredient name and unit. |
| `app/api/routes/analytics_routes.py` | `/consommation` now returns stored records. `/ecarts` returns the grouped gaps. | Response bodies for those two paths. |

## Consumption calculation

| File | Why | Contract |
| --- | --- | --- |
| `app/services/consommation_service.py` | Added `theoretical_for_sale`. It multiplies each sold dish by its recipe and does not change stock. | New method only. Existing stored-row methods remain. |
| `app/api/routes/consommation_routes.py` | `GET /api/consommations/theoriques/vente/{sale_id}` exposes that calculation. | **New path.** `GET /theoriques` and `GET /reelles` still return stored consumption rows. |

A cancelled sale is still included in this calculation. The response sets `cancelled` and explains that cancellation does not reverse stock.

## AI generation

These files add generation beside the existing save endpoints. Saving a row is still `POST /api/predictions` and `POST /api/optimisations`.

| File | Why | Contract |
| --- | --- | --- |
| `app/schemas/ai_schema.py` | Request bodies for a forecast, a quality assessment, a mapping confirmation, and a purchase recommendation. | New schemas. Existing create schemas are unchanged. |
| `app/ai/errors.py` | One error type for mapping, history, and runtime failures. | New. |
| `app/ai/mapping.py` | Matches an ingredient to a model product by name and unit, or by a confirmed mapping. | New. |
| `app/ai/product_mapping.json` | Starts empty. Confirmations are written here. | New data file, not a database table. |
| `app/ai/runtime.py` | Runs the LSTM script in the PyTorch interpreter and the quality script in the XGBoost interpreter. The purchasing function runs in the API process. | New. |
| `app/ai/integration.py` | Maps ids, checks history, calls the adapters, and shapes the response. | New. |
| `app/ai/adapters/lstm_adapter.py` | Calls the real model when the payload contains `ai_product_id`. The old placeholder remains for any other payload. | Existing placeholder callers still receive the old response. |
| `app/ai/adapters/freshness_adapter.py` | Calls the real model when the payload contains a product id. | Same pattern. |
| `app/ai/adapters/optimizer_adapter.py` | Calls the purchasing function when the payload contains `demand_forecast`. | Same pattern. |
| `app/services/prediction_service.py` | Thin methods for catalog, mapping, training report, and forecast generation. | New methods. |
| `app/services/optimizer_service.py` | Thin method for a recommendation. | New method. |
| `app/services/lot_service.py` | Thin method for a quality estimate. | New method. |
| `app/api/routes/prediction_routes.py` | `POST /generate`, `GET /catalog`, `GET /mappings`, `POST /mappings`, `GET /training-report`. Static paths are registered before `GET /{prediction_id}`. | **New paths.** Existing create, list, and get paths are unchanged. |
| `app/api/routes/optimisation_routes.py` | `POST /generate`, registered before `GET /{optimization_id}`. | **New path.** |
| `app/api/routes/lot_routes.py` | `POST /{lot_id}/estimate-quality`. | **New path.** When `save_on_lot` is true it writes `estimated_limit_date` only. |

## Tests

| File | Why |
| --- | --- |
| `tests/test_stockwise.py` | Forces `DATABASE_URL=sqlite:///./test_stockwise.db` inside the test process. The original used `setdefault`, so an already exported database URL could reach a real database. |
| `tests/test_integration_fixes.py` | Covers unit grouping, the stock threshold, lot and sale route order, recipe consumption without a stock change, and mapping rules. |
| `tests/test_model_inference.py` | Calls the real LSTM, the real quality model, and the purchasing function through the API. |

## Left unchanged on purpose

- Sale cancellation still appends `" | cancelled"` to the note. It does not delete the sale, remove its consumption, or move stock. Sales never reduced stock in the original service, so there is no inventory movement to reverse. A full reversal needs a decision from the backend owner.
- Creating or editing a lot does not change the aggregate stock balance.
- `GET /api/consommations/theoriques` and `GET /reelles` still return the same stored rows. The computed recipe result is the new sale endpoint.
- No authentication, no new tables, and no change to supplier, purchase-order, or delivery storage. Those values are accepted on the recommendation request.
- CORS stays `allow_origins=["*"]` as in the original `main.py`.
