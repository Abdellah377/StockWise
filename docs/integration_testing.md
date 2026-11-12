# Integration testing

Run every command from `StockWise-Integrated` unless a command says otherwise. The API interpreter is `backend\.venv\Scripts\python.exe`.

## Automated results

| Command | Result |
| --- | --- |
| `backend\.venv\Scripts\python.exe -m pytest -q --tb=short` | 28 passed, 1 warning, 6.15s. This run happened before `test_model_inference.py` existed. |
| `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_inference.py -q --tb=short` | 1 passed, 1 warning, 11.46s. |
| `backend\.venv\Scripts\python.exe ai\tests\test_purchasing_optimizer.py` | 11 tests, OK, 0.007s. |

The warning is `pytest-asyncio` reporting an unset loop scope, plus a Starlette deprecation in `TestClient`. Packages were not upgraded to remove it.

`test_stockwise.py` sets `DATABASE_URL` to `sqlite:///./test_stockwise.db` and `APP_ENV` to `testing` before the application is imported. The file is not deleted between tests, so assertions filter by the ids they create. This file is separate from `backend/stockwise_integrated.db`.

## What the automated tests cover

`backend/tests/test_integration_fixes.py`

- Dashboard consumption is grouped by unit and has no mixed `total_consumption`.
- An ingredient with threshold 5 and quantity 4 is a low-stock alert. Adding 3 removes the alert.
- `GET /api/lots/expires` and `GET /api/lots/proches-expiration` are not parsed as integer ids.
- `GET /api/ventes/periode` without dates returns a validation error for the query, not for a sale id.
- A sale of 4 dishes with 0.25 kg per dish reports 1.0 kg of theoretical consumption, and the stock balance stays 0.
- A name and unit must match before a model product is accepted. A different name requires a confirmation.

`backend/tests/test_model_inference.py`

- Demonstration forecast for Tomato / `ING001`: seven days, unit `kg`, weekly total equal to the sum of the days, `demo_data: true`.
- Quality estimate for a lot: freshness 4, age 2 days, intake 8.5 °C, packaging `cardboard`, assessment date 2026-11-11. The official expiration stays 2026-12-01. `estimated_limit_date` is saved and is a different date.
- Recommendation from those seven days, safety stock 1, one supplier at price 12 and lead time 1, aggregate stock. `order_created` is false and the recommended quantity is not negative.

The existing teammate tests in `test_stockwise.py`, `test_lots.py`, `test_stocks.py`, `test_analytics.py`, and `test_ventes.py` are included in the 28 passed. None of their assertions were removed.

## Browser walkthrough

Both processes were running: the API at http://127.0.0.1:8000 and the interface at http://localhost:3000. The operational database was `backend/stockwise_integrated.db`. The walkthrough used that file, not the teammate's MySQL database.

| Step | What the page showed |
| --- | --- |
| Ingredient | Tomato, Vegetables, kg, minimum 5. |
| Inventory | Entry of 4 kg, then an exit of 1 kg. Balance 3 kg. Both movements listed. Tomato stayed on the low-stock list because 3 is below 5. |
| Menu | Service Lunch, dish Tomato salad at 12.5, recipe line Tomato 0.25 kg per dish. |
| Sale | 4 dishes, total 50. The page states that a sale does not reduce stock. |
| Consumption | Theoretical use 1 kg. Actual 1.2 kg. Deviation 0.2 kg. Stock stayed at 3 kg after the sale, the consumption record, and two lots. |
| Lots | One lot of 2.5 kg expiring 2026-11-14 appeared under "within 7 days". One lot of 1 kg dated 2026-11-01 appeared under "Expired". |
| Forecast | Tomato mapped to ING001. Demonstration history produced seven days whose sum is 42.119 kg. 2026-01-06 is 0 kg because Tuesday is a closed day in the saved model. The page labels the result as demonstration data and refuses to save it. |
| Quality | Lot #1, freshness 4, age 2 days, 8.5 °C, cardboard. Remaining quality life 6 days, estimated limit 2026-11-17. Official expiration stayed 2026-11-14. The page says no historical-mean fallback is stored. |
| Purchasing | The demonstration forecast was loaded and labeled. Aggregate stock 3 kg was used. Lot total 3.5 kg was reported and not added. Recommendation 36.316 kg from Market, estimated cost 435.79, explicitly not a purchase order. |
| Dashboard | Consumption shown only in kg: 1.2 actual, theoretical 1, deviation 0.2. Low stock and the expiring lot, with the estimated date beside the official date. |
| Training report | Saved scores only. LSTM R² and WAPE are labeled as not pooled across units. Shelf-life error is split into perishable and long-life. The page says the figures are not live. |

## Not claimed

- A sale does not reduce stock. The consumption test checks that the balance stays 0.
- Cancellation does not reverse a movement, because no movement was created.
- The quality model was not asked to invent a freshness score. The test supplied one.
- No purchase order row exists after a recommendation.
