# StockWise interface

This folder is the React application for the integrated project. It calls the FastAPI backend. It does not contain a mock-data mode.

Install and start it from this folder:

```text
npm install
npm run dev
```

During local development, the API base address defaults to `http://localhost:8000` and can be changed from Settings. Production builds use only `VITE_API_BASE_URL`; users cannot redirect the production client to another API.

Startup for the API and the model interpreters is in the `README.md` one level up.
## Environment

Local development uses:

```text
VITE_API_BASE_URL=http://localhost:8000
```

For an Azure Static Web Apps build, set `VITE_API_BASE_URL` to the HTTPS URL of the StockWise Container App API. Production builds fail when this variable is missing; the application never silently falls back to localhost. This value is a public API location, not a secret. Do not place database credentials, signing keys, administrator credentials, or LLM keys in any `VITE_` variable.

Access tokens are kept only in application memory. Refreshing the page intentionally requires another sign-in.

`public/staticwebapp.config.json` rewrites client-side routes such as `/assistant` and `/forecast` to `index.html` while leaving static assets untouched.
