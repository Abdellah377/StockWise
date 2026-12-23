# StockWise Assistant V2 — Implementation Report

Branch: `experiment/lstm-improvement` (local only; not committed or deployed).

## 1. What was delivered

- Deterministic purchasing-plan workflow that no longer asks the manager for
  ingredients or stock it can read itself.
- Fully isolated simulated purchasing plan (41 V6 products) using the real
  optimizer, 2026-01-01 reference date, simulated inventory/lots/suppliers.
- Simulation recommendations are never persisted and never become orders.
- Expanded read-only tools: inventory, low stock, expiry, V6 forecast/comparison,
  shortage risk, XGBoost quality, one-item recommendation, complete plan, sales,
  popular dishes, consumption, recipes, operations dashboard.
- One V6 batch inference for all 41 products, cached by resolved start date.
- Persistent, owner-scoped conversations in SQLite/MySQL.
- Versioned structured response with a discriminated component union.
- React Generative UI: forecast, comparison, inventory, stock risk, recommendation,
  purchasing plan, expiry, sales trend, popular dishes, consumption, recipes, KPIs.
- Repeated the forecast card in ForecastPage and AssistantPage.
- Safe Markdown renderer; no HTML/JSX execution and no `dangerouslySetInnerHTML`.
- Conversation history, new chat, delete, refresh continuity, copy, cancel,
  auto-scroll, keyboard form, honest loading state, frontend timeout alignment.
- Configurable provider timeout/retries/output limits; bounded model concurrency.
- Evaluation harness with 20 required scenarios and a machine-readable result file.

## 2. Before / after

### Before

> Manager: “What should I buy this week?”
>
> Assistant: asks the manager which ingredients to purchase and to enter current
> inventory quantities.

### After

> Manager: “What should I buy this week?”
>
> Assistant: “Simulated purchasing plan for 2026-01-01 to 2026-01-07: 41
> ingredients calculated, 37 need a purchase, estimated cost 9634.14 MAD.
> Largest quantities: Eggs 230 unit; Tomato 40.324 kg; Milk 22.333 L; Rice
> 20.453 kg. Simulated scenario for the synthetic SIM001 dataset. Nothing was
> saved or ordered.”
>
> Rendered component: complete 41-row purchasing-plan table, coverage summary and
> one **Simulation data** badge.

Other verified examples:

- “Forecast tomato demand.” → 49.176 kg, seven dates, 2026-01-06 = 0, V6 model.
- “Compare tomato and potato demand.” → Tomato 49.176 kg, Potato 56.168 kg.
- “Which ingredients may run out?” → 33 simulated shortage rows.
- “What if I want 2 kg of additional safety stock for Tomato?” → 42.324 kg.
- “Why do you recommend that purchasing quantity?” → explains optimizer inputs.
- “What if my delivery arrives in three days?” → explains that the forecast start
  does not move.
- “Quels ingrédients dois-je acheter cette semaine ?” → French plan reply.
- “Check my inventory.” → database stock (3 kg Tomato), not invented.

## 3. Files

### Created

- `backend/app/models/assistant.py`
- `backend/app/repositories/assistant_repository.py`
- `backend/app/ai/assistant/tool_schemas.py`
- `backend/app/ai/assistant/workflows.py`
- `backend/app/ai/assistant/simulation.py`
- `backend/app/ai/assistant/components.py`
- `backend/alembic/versions/20261224_0003_assistant_conversations.py`
- `backend/scripts/assistant_eval.py`
- `backend/tests/test_assistant_v2.py`
- `frontend/src/components/assistant/DemandForecastCard.jsx`
- `frontend/src/components/assistant/AssistantComponents.jsx`
- `frontend/src/components/assistant/MarkdownText.jsx`
- `frontend/src/components/assistant/AssistantComponents.test.jsx`
- `docs/assistant_v2_architecture.md`
- `docs/assistant_v2_implementation_report.md`
- `docs/assistant_v2_evaluation.md`

### Modified

- `backend/app/ai/assistant/agent.py` — deterministic-first orchestration,
  persistent memory, grounding guard, bounded loop.
- `backend/app/ai/assistant/tools.py` — 13 typed read-only tools and components.
- `backend/app/ai/assistant/llm_provider.py` — timeout/retry/token controls.
- `backend/app/api/routes/assistant_routes.py` — chat + conversation endpoints.
- `backend/app/schemas/assistant_schema.py` — V2 response/component schemas and
  conversation contracts.
- `backend/app/core/configuration.py` — assistant timeout/retry/token settings.
- `backend/app/models/__init__.py` — conversation models.
- `backend/app/ai/integration.py` — batch forecast, cache, date validation.
- `backend/app/ai/runtime.py` — `predict_demand_batch`, bounded concurrency.
- `ai/scripts/infer_lstm_v6.py` — `predict_all` mode (no model changes).
- `frontend/src/pages/AssistantPage.jsx` — chat, history, components, UX.
- `frontend/src/pages/ForecastPage.jsx` — reused `DemandForecastCard`.
- `frontend/src/services/stockwise.js` — assistant conversation API and longer timeout.
- `frontend/src/services/api.js` — external abort signal support.
- `backend/tests/test_assistant.py`, `backend/tests/test_v6_forecast.py` — V2 contracts.

No LSTM weights, scalers, XGBoost artifact or optimizer mathematics were changed.

## 4. Database migration

Migration `20261224_0003_assistant_conversations.py`:

- creates `assistant_conversations`;
- creates `assistant_messages` with cascade delete;
- additive and reversible; no existing rows changed.

Verified:

```text
upgrade head                  → assistant tables present
downgrade 20261223_0002      → assistant tables removed
upgrade head                  → assistant tables recreated
```

## 5. Tests

| Command | Result |
|---|---|
| `backend\.venv\Scripts\python.exe -m pytest -q` | **87 passed, 2 skipped** |
| `cd frontend; npm test` | **4 files, 7 tests passed** |
| `cd frontend; $env:VITE_API_BASE_URL='https://stockwise.example.com'; npm run build` | **built successfully** |
| `backend\.venv\Scripts\python.exe backend\scripts\assistant_eval.py` | **18 passed, 0 failed** |
| Alembic upgrade/downgrade/upgrade | **passed** |

The 2 skipped tests are the opt-in MySQL integration tests.

## 6. Live provider checks

Configured provider was used directly through `/api/assistant/chat`:

| Question | Tools | Latency | Observation |
|---|---|---|---|
| “Could you check the records for Tomato?” | `get_inventory` | 1.87 s | accurate 3.0 kg stock, 5 kg minimum, lots, inventory component |
| “Find Tomato in the database and tell me its unit.” | `get_inventory` | 1.41 s | replied “kg” |
| “Bonjour, comment peux-tu m’aider avec mon restaurant ?” | none | 1.03 s | French free-form answer |

These are live-model checks, not mocked evaluations. Deterministic workflows
(including the plan and forecast) do not call the LLM.

## 7. Measured performance and memory

Local Windows measurements:

| Measurement | Value |
|---|---|
| Cold V6 `predict_all` (41 products) | ~11.9 s, ~455 MB peak |
| Cached 41-item simulated plan | ~0.17–0.39 s |
| Cached 18-scenario evaluation suite | 18/18 pass; plan cold 15.0 s, subsequent forecast 132 ms |
| API idle working set | ~100 MB |
| API cached-plan memory delta | ~0 MB |

Azure implication: one cold V6 process plus the API fits comfortably in the
~4 GB VM. Concurrent cold requests are the risk, so heavy model subprocesses are
serialized (`Semaphore(1)` for V6 and XGBoost). This reduces peak memory at the
cost of queuing. No Redis or extra service was introduced.

## 8. Azure compatibility

- Existing Dockerfile already copies `ai/`, including the V6 bundle and simulation
  CSV. `requirements-container.txt` already has CPU torch/pandas/numpy/xgboost.
- The new tables are created by Alembic (production) or `create_all` (local).
- No new external service or port is required.
- `FORECAST_DATA_SOURCE=simulation` is required for the demo plan because the
  deployed database does not have operational V6 history.
- The production frontend build requires HTTPS `VITE_API_BASE_URL`.

## 9. Remaining limitations

1. **Operational V6 is still blocked by missing real history.** The local
   operational DB has 42 days of consumption and no customer counts. Operational
   forecasting/planning returns explicit missing-data errors.
2. **Operational supplier prices are not stored**, so operational cost is `None`
   unless the caller supplies suppliers. Simulated cost is clearly synthetic.
3. **No streaming.** The UI shows one honest running status (“Checking validated
   records and calculations…”), not per-tool phases. Components appear only after
   the complete validated response.
4. **Free-form LLM prose is not exhaustively fact-checked.** Numeric results are
   rendered from backend components, and contradictory failure language is
   replaced by a tool summary, but arbitrary prose claims outside components are
   not independently verified.
5. **Cold-start latency** is dominated by loading PyTorch and the three
   checkpoints (~12 s). A warm worker would remove it but adds lifecycle risk.
6. **No offline sales/cost model.** The assistant reports only what the database
   stores.

## 10. Local launch

```text
# terminal 1
cd backend
.venv\Scripts\activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# terminal 2
cd frontend
npm run dev
```

`backend/.env` for the local demonstration:

```text
FORECAST_DATA_SOURCE=simulation
FORECAST_STORE_ID=
ASSISTANT_PROVIDER=compatible
ASSISTANT_MODEL=openai/gpt-oss-20b
ASSISTANT_BASE_URL=https://api.groq.com/openai/v1
ASSISTANT_API_KEY=<kept local, not committed>
```

Open `http://localhost:3000/assistant`.

## 11. Acceptance checklist

| Criterion | Status |
|---|---|
| Whole-application questions | Implemented (inventory, expiry, demand, purchasing, sales, recipes, dashboard) |
| Retrieves information itself | Verified; plan no longer asks for stock |
| No manual stock requests | Verified in plan/forecast replies |
| Simulated complete plan | 41/41 calculated, isolated, non-persistent |
| V6 only | Yes; batch `predict_all` uses the same V6 bundle |
| XGBoost + optimizer functional | Existing tests pass; optimizer unchanged |
| Multi-step / follow-up | Verified (safety stock, delivery, active ingredient, why) |
| Components inside messages | Verified frontend tests and live API payloads |
| Component values match backend | Exact reference assertions |
| History survives refresh | Conversation detail endpoint + localStorage |
| Unauthorized access prevented | Owner-scoped repository and 404 behavior |
| Existing features | Full backend/frontend suites pass |
