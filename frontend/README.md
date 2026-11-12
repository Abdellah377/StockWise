# StockWise interface

This folder is the React application for the integrated project. It calls the FastAPI backend. It does not contain a mock-data mode.

Install and start it from this folder:

```text
npm install
npm run dev
```

The API base address is `VITE_API_BASE_URL` in `.env`, defaulting to `http://localhost:8000`. Change it from Settings in the running app if the API is on another address.

Startup for the API and the model interpreters is in the `README.md` one level up.
