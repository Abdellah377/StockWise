# StockWise AI purchasing assistant

The assistant is one chat loop. A configured language model chooses from five tools. Purchase quantities come only from the existing purchasing optimizer. The language model explains those results and does not replace them.

The page is **AI assistant** in the sidebar. The browser sends the message to `POST /api/assistant/chat`. The API key never goes to the browser.

## Configuration

Add these values to `backend/.env`. Do not commit a real key.

```text
ASSISTANT_PROVIDER=openai
ASSISTANT_MODEL=openai/gpt-oss-20b
ASSISTANT_API_KEY=
ASSISTANT_BASE_URL=
```

`ASSISTANT_PROVIDER` is `openai`, `ollama`, or `compatible`.

- `openai` uses `https://api.openai.com/v1` when `ASSISTANT_BASE_URL` is empty. An API key is required.
- `ollama` uses `http://127.0.0.1:11434/v1` when the base URL is empty. No key is required. The model must support tool calling.
- `compatible` requires both a base URL ending in `/v1` behavior (`/chat/completions`) and an API key.

If these values are missing, the chat endpoint returns a configuration error and does not invent a recommendation.

No extra Python package is required. The API process already has `httpx`.

## Tools

| Tool | What it uses | What it does not do |
| --- | --- | --- |
| `get_inventory` | Ingredient, stock, and lot records | Add lot quantities to the aggregate balance |
| `get_demand_forecast` | Existing LSTM adapter and the verified name-and-unit mapping | Fill missing consumption days or save a prediction |
| `get_quality_life` | Stored official expiration and saved estimated limit | Invent assessment values or change the official date |
| `generate_purchase_recommendation` | Existing optimizer through `recommend_for_manager` | Create a purchase order or invent a supplier price |
| `get_purchasing_summary` | The same optimizer for at most three supported ingredients closest to their minimum | Forecast every ingredient in one request |

A new quality estimate runs only when the manager supplies the assessment date, supplier-reported age, freshness score, intake temperature, and packaging type. The result is not saved onto the lot.

Saved forecasts store a weekly total, not the seven daily values, so the assistant does not reuse them as a daily forecast. It asks the LSTM again and does not save that run.

There is no supplier, price, lead-time, or incoming-delivery table. The optimizer therefore cannot confirm a supplier arrival or a cost. The requested delivery date is checked against the current seven-day forecast. It is not used as the forecast start.

## Conversation

The API keeps the last few messages in memory for the current process, under a `conversation_id`. Restarting the API clears them. Nothing is written to a new database table.

The assistant cannot create purchase orders, change stock, delete ingredients, or record sales. Those actions are not tools.

## Startup

From `StockWise-Integrated`, double-click `start-stockwise.bat`, or start the two processes separately:

```text
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run that command in `backend`. Then, in `frontend`:

```text
npm run dev
```

Open `http://localhost:3000/assistant`.
