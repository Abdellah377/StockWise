# StockWise

Restaurant stock, recipes, sales, and three existing AI tools in one application.

The FastAPI backend remains the source of truth. The React app calls that API. The V6 LSTM demand model and XGBoost quality model are the trained files from the AI project. They are not retrained here. V6 is the only demand model; the retired 28-day LSTM is gone.

## What you need

- Python 3.10, used only for the API.
- Node.js 18 or newer.
- The existing PyTorch environment for demand forecasts:
  `C:\Users\Gigabyte\anaconda3\envs\pytorch-ids\python.exe`
- The existing base Anaconda environment for quality-life estimates:
  `C:\Users\Gigabyte\anaconda3\python.exe`

Those two model environments are not modified. The API does not install PyTorch or XGBoost.

## Start with one double-click

Double-click `start-stockwise.bat` in this folder. It starts the API and the interface, then opens http://localhost:3000. Leave the two windows it opens on screen while you use the app. Close them when you want to stop.

The commands below are the same startup, done by hand.

## Start the API

From `StockWise-Integrated/backend`:

```text
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On this machine the teammate's original virtual environment points at another computer, so a new `.venv` was created from `requirements.txt`. Do not point `DATABASE_URL` at the teammate's MySQL database unless that is intentional. The example file uses a local SQLite file, `stockwise_integrated.db`, created in the directory where you start the API.

Open http://127.0.0.1:8000/docs for the generated API reference.

## Demand forecasting environment

V6 is the only demand model and the environment chooses its history source.

- `FORECAST_DATA_SOURCE=simulation` uses the synthetic SIM001 dataset for local demonstration. Forecasts are marked synthetic and cannot be saved or used for purchasing.
- `FORECAST_DATA_SOURCE=operational` uses real records. It also needs `FORECAST_STORE_ID` (a V6 bundle store) plus complete daily consumption and real customer counts from 2021-01-01 to the forecast origin. Missing history returns an explicit `operational_history_unavailable` error.

See `docs/v6_migration.md` for the full contract and the current operational-data limits.

## Start the interface

From `StockWise-Integrated/frontend`:

```text
npm install
npm run dev
```

Open http://localhost:3000. The interface expects the API at http://localhost:8000. Change that address from Settings if needed.

## Tests

From `StockWise-Integrated`:

```text
backend\.venv\Scripts\python.exe -m pytest
```

The tests use `test_stockwise.db` in this folder. They do not use the operational SQLite file and they do not open MySQL.

The purchasing rules can also be checked on their own:

```text
backend\.venv\Scripts\python.exe ai\tests\test_purchasing_optimizer.py
```

## Layout

```text
StockWise-Integrated/
├── backend/     FastAPI application
├── frontend/    React interface
├── ai/          Trained models, inference code, and the purchasing rules
├── docs/        Integration notes
└── README.md
```

`Backend-Original`, `Frontend-Original`, and `AI-Original` are untouched source copies.
