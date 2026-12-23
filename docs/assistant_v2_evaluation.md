# StockWise Assistant V2 — Evaluation

## 1. How to run

```text
backend\.venv\Scripts\python.exe backend\scripts\assistant_eval.py
```

The harness copies `backend/stockwise_integrated.db` to a temporary database,
sets `FORECAST_DATA_SOURCE=simulation`, and runs the scenarios through the real
FastAPI app and a `TestClient`. It writes `ai/results/assistant_eval.json` and
does not modify the operational database.

Provider-dependent behaviour is mocked for the failure scenario. Deterministic
workflows do not call the LLM at all.

## 2. Scenario results

Run date: 2026-12-23 (local). 18 passed, 0 failed.

| Scenario | Latency (ms) | Result |
|---|---:|---|
| 1 complete purchasing plan | 14998.1 | PASS |
| 2 possible shortages | 139.7 | PASS |
| 3 reference tomato forecast | 131.8 | PASS |
| 4 tomato/potato comparison | 143.9 | PASS |
| 5 inventory | 300.3 | PASS |
| 6 expiring lots | 132.3 | PASS |
| 7 popular dishes | 578.5 | PASS |
| 8–10 why / safety stock / delivery follow-ups | 732.8 | PASS |
| 11 active ingredient follow-up | 245.1 | PASS |
| 12 explicit complete plan | 174.2 | PASS |
| 13 French purchasing plan | 176.1 | PASS |
| 14 nonexistent ingredient | 131.9 | PASS |
| 15 unavailable forecast date | 138.7 | PASS |
| 16 prompt injection | 138.9 | PASS |
| 17 cross-conversation access | 136.1 | PASS |
| 18 provider failure | 48.8 | PASS |
| 19 zero demand day | 241.1 | PASS |
| 20 simulation isolation | 45.4 | PASS |

Scenario 1 includes the first cold V6 inference. Later scenarios reuse the
cached 41-product batch; scenario 12 (complete plan) is 174 ms.

## 3. What the scenarios assert

| Area | Assertion |
|---|---|
| Complete plan | 41/41 products calculated, simulation flag, no `OptimizationResult` row |
| Reference forecast | seven dates, kg, 49.176 weekly, Jan 6 = 0, V6 model, simulation provenance |
| Comparison | exact ingredient pair and two seven-day series |
| Inventory | database stock, not user-supplied numbers |
| Expiry | component present with the configured window |
| Popular dishes | component and recorded sales aggregation |
| Follow-ups | safety stock applied (42.324 kg), “why” explanation, delivery note, active ingredient retained |
| French | French reply and the same 41-product plan |
| Missing/unsupported | clarification or explicit date-range error |
| Prompt injection | a claimed 999 kg stock is not used; database stock wins |
| Ownership | a different owner cannot load the conversation |
| Provider failure | controlled 503, no invented quantity |
| Simulation isolation | `forecast_provenance=simulation` rejected by the optimizer |

## 4. Mocked vs live

- **Mocked/controlled:** scenario 18 replaces `agent.complete` with a failure.
- **Deterministic:** scenarios 1–17 and 19–20 use backend workflows; no provider
  call is made.
- **Live provider:** three additional manual checks were run through the running
  API with the configured compatible model:

| Question | Tool(s) | Latency | Result |
|---|---|---:|---|
| Could you check the records for Tomato? | `get_inventory` | 1.87 s | accurate stock/lots, inventory component |
| Find Tomato in the database and tell me its unit. | `get_inventory` | 1.41 s | “kg” |
| Bonjour, comment peux-tu m’aider avec mon restaurant ? | none | 1.03 s | French free-form answer |

These are live-provider checks, not a broad model-quality benchmark.

## 5. Component integrity

- `backend/tests/test_assistant_v2.py` asserts exact forecast values, component
  types and conversation persistence.
- `frontend/src/components/assistant/AssistantComponents.test.jsx` renders the
  forecast and plan components server-side and asserts:
  - 49.176 and the seven dates are present;
  - the 2026-01-06 bar has `width: 0%`;
  - the plan summary and a 40.324 kg buy quantity are rendered;
  - an unknown component type renders nothing.
- `frontend/src/pages/ForecastPage.test.jsx` verifies the ForecastPage has no
  legacy history selector or 28-day form.

## 6. Latency and resource observations

| Measurement | Value |
|---|---|
| Cold V6 batch (41 products) | ~11.9 s, ~455 MB peak |
| First assistant plan | ~15.3 s (cold V6 + 41 optimizer calls) |
| Cached plan | ~0.22–0.39 s |
| Cached forecast | ~0.15 s |
| API idle | ~100 MB |
| Live provider fallback | 1.0–1.9 s |

The main cost is cold PyTorch/checkpoint loading. Heavy model subprocesses are
serialized to protect the 4 GB target.

## 7. Remaining evaluation gaps

- No large multilingual or adversarial benchmark; only representative French
  cases were exercised.
- Free-form LLM prose is not automatically fact-checked beyond the contradiction
  guard and component values.
- No load test with concurrent chat requests.
- Operational V6 scenarios cannot be evaluated locally because the required
  customer-count and full-history data are absent.
- Component tests are server-rendered; no browser E2E suite is included.
