# StockWise Assistant V2 — Architecture

## 1. Goals

Assistant V2 turns the purchasing-only chatbot into a single-agent restaurant
management assistant. It answers inventory, expiry, demand, purchasing, sales,
recipes and dashboard questions, and renders grounded React components directly
inside messages.

Core principles:

- **Deterministic first.** Common business requests run a backend workflow; the
  LLM is not asked to rediscover the workflow.
- **Tool results are the truth.** The LLM never owns quantities, identities,
  dates, prices or recommendations.
- **Simulation is isolated.** Synthetic V6 demand can produce a fully calculated
  simulated purchasing plan, but it never reads operational stock, writes a
  record or creates a purchase order.
- **One agent.** No multi-agent framework, RAG, vector store or queue.

## 2. Component diagram

```mermaid
flowchart LR
  U[Manager] --> F[AssistantPage.jsx]
  F -->|POST /api/assistant/chat| R[assistant_routes.py]
  R --> A[agent.chat]
  A --> W[workflows.py deterministic router]
  W --> T[tools.py registry]
  W --> SIM[simulation.py]
  A --> L[llm_provider.complete]
  L --> P[OpenAI-compatible provider]
  A --> M[AssistantRepository]
  M --> DB[(assistant_conversations / assistant_messages)]
  T --> DB2[(ingredients, stocks, lots, sales, recipes, consumption)]
  T --> V[V6 batch inference]
  T --> X[XGBoost quality]
  T --> O[purchasing_optimizer.py]
  SIM --> V
  SIM --> O
  A --> C[components.py validated components]
  C --> F
```

## 3. Responsibilities

| Layer | Module | Responsibility |
|---|---|---|
| HTTP | `backend/app/api/routes/assistant_routes.py` | Chat, conversation list/detail/delete, auth principal |
| Orchestration | `backend/app/ai/assistant/agent.py` | Deterministic-first routing, LLM loop, grounding guard, persistence |
| Deterministic workflows | `backend/app/ai/assistant/workflows.py` | Intent detection, ingredient resolution, replies |
| Simulation scenario | `backend/app/ai/assistant/simulation.py` | Isolated simulated inventory, lots, suppliers and plan |
| Tool registry | `backend/app/ai/assistant/tools.py` | Read-only business tools, dispatch, typed validation |
| Tool schemas | `backend/app/ai/assistant/tool_schemas.py` | Pydantic argument models and JSON schemas |
| Components | `backend/app/ai/assistant/components.py` | Trusted component builders (no LLM values) |
| Response schema | `backend/app/schemas/assistant_schema.py` | Discriminated component union and API contracts |
| Memory | `backend/app/repositories/assistant_repository.py` | Owner-scoped conversations, bounded history, context |
| Provider | `backend/app/ai/assistant/llm_provider.py` | Compatible chat-completions transport only |
| UI | `frontend/src/pages/AssistantPage.jsx` | Chat, history, components, cancellation, copy |
| UI registry | `frontend/src/components/assistant/AssistantComponents.jsx` | Trusted type → React component |
| Forecast card | `frontend/src/components/assistant/DemandForecastCard.jsx` | Reused by ForecastPage and assistant |

## 4. Deterministic routing

`workflows.run(db, message, context)` returns a complete result or `None`.
Recognised workflows:

| Request | Backend action |
|---|---|
| What should I buy this week? / complete plan / French equivalent | V6 batch forecast + real optimizer over all 41 products |
| Which ingredients may run out? | Demand vs stock shortage analysis |
| Forecast one ingredient | V6 batch forecast (cached) |
| Compare two or more ingredients | V6 batch forecast + comparison component |
| Check inventory / low stock | Database stock, minimums, lots |
| Which ingredients expire soon? | Simulated lots or real lots depending on environment |
| Most popular dishes / sales / revenue | SQLAlchemy aggregation over sales |
| Recipes / dish ingredients | Recipe + ingredient query |
| Why do you recommend that? | Stored optimizer result/context |
| What if I add 2 kg? | Re-run optimizer with validated safety stock |
| What if delivery arrives in 3 days? | Re-run recommendation, explain forecast start |
| What about the ingredient we discussed? | Resolve active ingredient from context |
| Unsupported demand/forecast request | Clarifying question |

The LLM fallback handles everything else, with the same tool registry that the
workflows use.

## 5. Tool inventory

All tools are read-only. Purchase quantities come only from
`ai/src/purchasing_optimizer.py`.

| Tool | Arguments (validated) | Returns |
|---|---|---|
| `get_inventory` | optional exact ingredient | stock, minimum, status, lots; inventory component |
| `get_low_stock` | none | at/below-threshold and missing stock rows |
| `get_expiring_lots` | `within_days` 1–60, optional ingredient | expired/expiring lots; expiry component |
| `get_demand_forecast` | one or up to 41 names, optional date | V6 seven-day forecasts; forecast/comparison component |
| `get_shortage_analysis` | optional date | demand-vs-stock gaps; stock-risk component |
| `get_quality_life` | ingredient or lot + assessment fields | official/saved quality dates or non-persistent XGBoost estimate |
| `generate_purchase_recommendation` | exact ingredient, optional delivery date, safety stock ≥ 0 | optimizer recommendation; recommendation component |
| `get_purchasing_plan` | optional safety stock, optional ingredient subset | complete plan, coverage summary, skipped reasons |
| `get_sales_summary` | optional date range | daily totals; sales-trend component |
| `get_popular_dishes` | limit 1–50 | quantity and revenue ranking |
| `get_consumption_summary` | optional ingredient, limit | grouped real/theoretical consumption |
| `get_recipes` | optional dish name | dish, recipe and ingredient lines |
| `get_operations_dashboard` | none | low stock, expired/expiring lots, consumption by unit |

Argument models live in `tool_schemas.py`; `run_tool` validates before dispatch.
The generated JSON schemas are passed to the LLM.

## 6. Response contract

`POST /api/assistant/chat` returns:

```json
{
  "conversation_id": "uuid",
  "message_id": 42,
  "reply": "The estimated weekly tomato demand is 49.176 kg.",
  "components": [
    {
      "type": "demand_forecast",
      "id": "forecast-a1b2c3",
      "data": {
        "ingredient_name": "Tomato",
        "unit": "kg",
        "forecast_start_date": "2026-01-01",
        "weekly_total": 49.176,
        "daily_predictions": [{"date": "2026-01-01", "quantity": 7.721}],
        "model_version": "lstm-demand-v6-multi-core",
        "provenance": "simulation",
        "highest_day": {"date": "2026-01-03", "quantity": 9.928}
      }
    }
  ],
  "simulation": true,
  "suggestions": ["Which ingredients may run out?"],
  "warnings": [],
  "tools_used": ["get_demand_forecast"],
  "recommendations": []
}
```

Component types:

| Type | Data |
|---|---|
| `demand_forecast` | ingredient, unit, period, weekly total, daily values, model, provenance, highest day |
| `demand_comparison` | per-ingredient weekly totals and daily series |
| `inventory_table` | ingredient, stock, minimum, status |
| `stock_risk` | stock, seven-day demand, gap, coverage, status |
| `purchasing_recommendation` | demand, usable stock, safety stock, buy quantity, delivery, cost |
| `purchasing_plan` | all plan rows, coverage summary, total cost, simulation flag |
| `expiring_lots` | lots, expiration, status, days left |
| `sales_trend` | daily totals and period total |
| `popular_dishes` | dish, quantity sold, revenue |
| `consumption_summary` | ingredient/unit real and theoretical totals |
| `recipes` | dish and ingredient lines |
| `kpi_summary` | operational KPI cards |

`AssistantChatResponse` uses a Pydantic discriminated union. Unknown types are
rejected before the response leaves the backend. The React registry maps only
trusted types; unknown or malformed components render nothing. No HTML, JSX or
`dangerouslySetInnerHTML` is accepted.

## 7. Persistent conversation memory

Tables (migration `20261224_0003`, additive and reversible):

- `assistant_conversations`: `id` UUID, `owner_username`, `title`,
  `context_json`, `created_at`, `updated_at`.
- `assistant_messages`: `id`, `conversation_id` FK cascade, `role`, `content`,
  `components_json`, `created_at`.

Ownership:

- The route resolves the authenticated `AdminPrincipal`.
- Every conversation read/delete filters on `owner_username`.
- A guessed/copied ID from another user returns 404, not the conversation.

Bounds:

- LLM receives at most 12 recent messages, each capped at 4,000 characters.
- Context stores only active ingredient, last forecast, last purchase, last plan,
  last intent and language.
- Conversation detail returns at most 40 messages.

Context fields:

```json
{
  "active_ingredient_name": "Tomato",
  "active_unit": "kg",
  "last_forecast": {"start": "2026-01-01", "ingredients": ["Tomato"]},
  "last_purchase": {"ingredient_name": "Tomato", "recommended_quantity": 42.324, "safety_stock": 2, "explanation": "..."},
  "last_plan": {"purchase_needed_count": 37, "top_purchases": []},
  "last_intent": "recommendation",
  "language": "en"
}
```

## 8. Simulation purchasing

`FORECAST_DATA_SOURCE=simulation` selects the synthetic V6 SIM001 dataset.

- Reference forecast start: **2026-01-01**.
- Reference delivery date: **2026-01-02**.
- Simulated batches are derived deterministically from the V6 weekly demand and
  the product index. Expiry dates are after the reference start.
- Simulated supplier prices and lead times are deterministic, marked simulation.
- The real purchasing optimizer runs on these inputs.
- `OptimizationResult`, `Prediction` and order tables are never written.
- The plan is labelled `simulation: true`; the UI shows one **Simulation data**
  badge per rendered component.
- Operational mode never accepts `forecast_provenance="simulation"`.

## 9. Reliability and grounding

- Deterministic workflows build replies and components from validated results.
- Tool results carry factual `reply` summaries; if the LLM contradicts a
  successful tool result with failure language, the backend summary replaces it.
- LLM tool arguments are validated by Pydantic before execution.
- Duplicate tool calls in one turn are cached; total calls are capped at 24 and
  rounds at 8.
- Provider timeouts are configurable (`ASSISTANT_REQUEST_TIMEOUT_SECONDS`, default
  90 s), with bounded retries and output-token limits.
- Hidden system prompts, raw tool JSON and model reasoning are not shown in the UI.

## 10. Performance

- V6 `predict_all` runs one inference for all 41 products.
- Simulation batch forecasts are cached by resolved start date and the cached
  dict is copied before use.
- Deterministic follow-ups reuse the cache; a cached plan is sub-second.
- Model processes are short-lived subprocesses; this avoids a long-lived worker
  but repeats model loading on a cold request.
- Inventory/sales endpoints still contain some per-row lookups; datasets are
  small (41 ingredients, hundreds of sale lines).

Measured locally (see implementation report): cold V6 batch ≈ 11.9 s and ≈ 455 MB
peak; cached 41-item plan ≈ 0.39 s; API idle ≈ 100 MB.

## 11. Known limitations

- The assistant is read-only: no purchase orders, stock writes or sales writes.
- Operational demand forecasting still requires the complete V6 store history and
  customer counts; the local operational database does not have them.
- The LLM can still produce unverified prose; numerical claims are represented by
  components and deterministic workflow replies, but free-form text is not fully
  fact-checked.
- Responses are not streamed; the UI shows one honest running status rather than
  fabricated per-tool phases.
- Sales/cost figures are only available where the database stores them.
