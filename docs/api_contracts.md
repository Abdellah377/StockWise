# API contracts used by the interface

Unchanged create, read, update, and delete operations keep the teammate's Pydantic models. OpenAPI at http://127.0.0.1:8000/docs is the source for those bodies. This page records the paths the interface actually calls, including the generation paths added for the models.

Errors from the new paths use FastAPI's `detail` field. It is a string for simple failures and an object with `code`, `message`, and details for V6 data-validation failures. The interface shows that message. It does not replace a failed call with sample data. An empty list renders an empty state.

## Operations

| Method and path | Request | Response the page uses | Page | Service |
| --- | --- | --- | --- | --- |
| `GET/POST/PUT/DELETE /api/ingredients` | Ingredient fields: `name`, `unit_of_measure` (`kg`, `g`, `L`, `ml`, `unit`), `min_threshold`, `unit_cost` | Ingredient rows | Ingredients | Existing ingredient service |
| `GET /api/ingredients/search?name=` | Query name | Matching rows. This search is still a substring match. | Ingredients | Existing repository search |
| `GET/POST/PUT/DELETE /api/services` | Service name | Service rows | Menu | Existing service layer |
| `GET/POST/PUT/DELETE /api/plats` | Dish name, price, availability | Dish rows | Menu | Existing dish service |
| `GET/POST/PUT/DELETE /api/recettes` and `POST /api/recettes/{id}/ingredients` | Recipe linked to one dish; ingredient id and quantity per dish | Recipe with ingredient lines | Menu | Existing recipe service |
| `GET/POST /api/ventes` | Sale date, service id, lines of dish id and quantity, optional note | Sale rows | Sales | Existing sale service |
| `POST /api/ventes/{id}/annulation` | None | The same sale, with `" \| cancelled"` appended to `note` | Sales | Existing cancellation. Stock is not moved. |
| `GET /api/ventes/periode?start=&end=` | Dates | Sales in that range | Sales | Existing query. This path is registered before `/{sale_id}`. |

## Consumption and stock

| Method and path | Request | Response the page uses | Page | Service |
| --- | --- | --- | --- | --- |
| `GET /api/consommations/theoriques/vente/{sale_id}` | None | `sale_id`, `cancelled`, `stock_impact: "none"`, and lines of recipe quantities. A missing recipe is a warning on that line, not a zero. | Consumption | `ConsommationService.theoretical_for_sale` |
| `POST /api/consommations/reelles` | Ingredient, service, period, theoretical quantity, real quantity | Stored row. Deviation is real minus theoretical. | Consumption | Existing create |
| `GET /api/consommations/reelles` and `GET /ecarts` | None | Stored rows. These are not the computed sale calculation. | Consumption | Existing repository |
| `GET /api/stocks`, `GET /api/stocks/{ingredient_id}` | None | Current balance. A missing row is `{id: 0, quantity: 0}`. | Inventory, dashboard | Existing stock service |
| `POST /api/stocks/entrees` and `POST /sorties` | Ingredient id and positive quantity | Updated balance and a movement. The first entry now stores `stock_id`. | Inventory | `InventoryService` |
| `GET /api/stocks/mouvements` | None | Movement history | Inventory | Existing repository |
| `GET /api/stocks/faibles` | None | Rows at or below `min_threshold`, including a missing row when the threshold is positive | Inventory, dashboard | `InventoryService.low_stock` |
| `GET/POST/PUT/DELETE /api/lots` | Ingredient, quantity, optional received date, official expiration, supplier, status | Lot rows. Dates omitted on create use the database default. | Lots | Existing lot service |
| `GET /api/lots/proches-expiration` | None | Official expiration from today through 7 days | Lots | `LotRepository.expiring_soon` |
| `GET /api/lots/expires` | None | Official expiration before now | Lots | `LotRepository.expired` |

A lot quantity is not added to the aggregate stock balance. The inventory page and the purchasing page keep those two quantities separate.

## Forecast

`POST /api/predictions/generate`

V6 is the only demand model. The application environment chooses the history source; the request never selects a model or a history source.

Request: `ingredient_id`, optional `ai_product_id`, optional `forecast_start_date`, and `save` (default false). In the simulation environment an omitted date defaults to the latest supported origin. In the operational environment the date is required.

Response: `estimated: true`, `demo_data`, `history_source`, `provenance` (`source`, `synthetic`, `store`, `dataset`, `forecast_origin`), `identity`, and `forecast` with seven `daily_predictions`, `weekly_total`, `unit`, `forecast_start_date`, `model_version` (`lstm-demand-v6-multi-core`), and `data_provenance`. The weekly total is the sum of the seven days.

History rules, enforced before the model runs:

- Simulation uses only the synthetic SIM001 dataset (`ai/data/stockwise_v6_sim001_2021_2025.csv`). It accepts no supplied history and cannot be mixed with operational records.
- Operational forecasts require the configured `FORECAST_STORE_ID` to be a V6 bundle store. An unknown restaurant is never renamed to SIM001.
- Operational history must contain the original 14 columns for all 41 products and every calendar day from the bundle `fit_start` (2021-01-01) through the forecast origin. Missing days, missing products, non-daily or duplicate consumption records and missing real customer counts are reported explicitly; nothing is padded or invented.
- The ingredient unit must match the V6 unit. The only alias is backend `unit` with model `pieces`, and the quantity is not converted. Grams are not converted to kilograms.
- Synthetic forecasts cannot be saved and cannot drive a purchasing recommendation.

`GET /api/predictions/catalog` returns the 41 V6 products, the learned Tuesday closure, lookback 14, horizon 7, the active `forecast_data_source`, the simulation date bounds and the operational store requirements. A runtime that is down is reported in `errors`. The catalog is not invented.

`POST /api/predictions/mappings` stores a confirmed link when the names differ. The body is `ingredient_id`, `ai_product_id`, and `confirm_different_names: true`. A mapping is rejected when the current ingredient name no longer matches the name that was confirmed.

`POST /api/predictions` still saves one row. The interface uses it to store the weekly total after an operational forecast. The seven daily values stay in the generate response because the existing prediction table has one quantity column.

Page: Forecast. Service: `PredictionService` through `LSTMAdapter`. Model: V6 ensemble `ai/models/lstm_v6/` (`checkpoint_best_s42.pt`, `s43`, `s44`).

## Quality life

`POST /api/lots/{lot_id}/estimate-quality`

Request: `ai_product_id`, `assessment_date`, `supplier_reported_age_days` (≥ 0), `freshness_score_1_to_5` (1–5), `intake_temperature_c`, and `packaging_type`. The packaging value must be one of the encoder categories returned by the catalog. Category is optional and is filled from the product map when omitted.

Response: `estimated: true`, `official_expiration_date`, `estimate.estimated_quality_limit_date`, `estimate.remaining_days`, and a note that the official date was not changed. `save_on_lot` defaults to true and writes only `lots.estimated_limit_date`.

The model artifact does not contain per-product historical means. Long-life products do not receive a fallback number. The response says so in `baseline_note`.

Page: Quality. Service: `LotService` through `FreshnessAdapter`. Model: `ai/models/xgboost_shelf_life.pkl`.

## Purchasing recommendation

`POST /api/optimisations/generate`

Request: `ingredient_id`, `ai_product_id`, `planning_start_date`, exactly seven `daily_predictions` for the seven dates that start on that day, optional `safety_stock`, `closed_weekdays`, `suppliers` (name, unit price, lead time), and `incoming_deliveries` (quantity, arrival date, optional official expiry). `use_lot_quantities` chooses one stock source. `forecast_provenance` may be `operational`, `simulation` or `unknown`; `simulation` is rejected. `save` defaults to false.

Response: `order_created: false`, `stock_source` (`aggregate_stock` or `lot_quantities`), `recommended_quantity`, supplier fields when a supplier was supplied, and warnings. Flexible quantities stay in kilograms or liters. Piece quantities are rounded up. The two stock sources are not added. If they differ, the response warns about the unused source.

There is no supplier, purchase-order, or delivery table. The recommendation is not submitted anywhere.

`POST /api/optimisations` still saves one row. The interface stores the recommended quantity and a shortened justification. It does not create an order.

Page: Purchasing. Service: `OptimizerService` through `OptimizerAdapter`. Model: none. The rules are `ai/src/purchasing_optimizer.py`. A forecast produced earlier can be pasted in; this path does not call the LSTM again.

## Analytics and the training report

| Method and path | Response | Page |
| --- | --- | --- |
| `GET /api/analytics/dashboard` | `consumption_by_unit` (one group per unit), `low_stock`, `lots_expiring` | Dashboard |
| `GET /api/analytics/consommation` | Stored consumption records | Dashboard |
| `GET /api/analytics/alertes` | Low stock, expired lots, lots expiring within 7 days | Dashboard |
| `GET /api/predictions/training-report` | `live: false`. V6 metadata (lookback, horizon, three-checkpoint ensemble) and the separate shelf-life errors. Legacy 28-day LSTM scores are no longer reported. | Training report |

The training report reads `ai/results/metrics/shelf_life_metrics.json` and reports saved V6 model metadata. It is not a new run.
