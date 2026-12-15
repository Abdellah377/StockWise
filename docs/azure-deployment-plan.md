# StockWise Azure deployment plan (no resources provisioned)

## Target architecture

- **Frontend:** React production build on Azure Static Web Apps Free. Set `VITE_API_BASE_URL` to the HTTPS Container Apps URL; retain `staticwebapp.config.json` for SPA fallback.
- **Backend:** CPU-only image on Azure Container Apps Consumption, initially 1 vCPU/2 GiB, minimum replicas 0 and maximum 1. This favors demo cost over cold-start latency.
- **Images:** Azure Container Registry, using the student allowance when eligible; otherwise price the selected SKU before provisioning.
- **Database:** Azure Database for MySQL Flexible Server, Burstable B1ms, 32 GiB storage, no HA/read replica for the demo. Require TLS identity verification and the reviewed Alembic/import procedure.
- **Secrets:** Container Apps secret references for `DATABASE_URL`, `ADMIN_PASSWORD_HASH`, `JWT_SIGNING_KEY`, and optional `ASSISTANT_API_KEY`. Never put secrets in Static Web Apps variables or `VITE_*` values.
- **Network/HTTPS:** platform-managed HTTPS for public endpoints. CORS contains only the exact Static Web Apps HTTPS origin. Start with MySQL public access constrained to reviewed operator and Container Apps environment egress addresses; assess private networking separately because it changes cost and complexity.

## Production configuration

Backend secrets: `DATABASE_URL`, `ADMIN_PASSWORD_HASH`, `JWT_SIGNING_KEY`; optionally `ASSISTANT_API_KEY` and `DATABASE_SSL_CA` when using a mounted CA file.

Backend non-secret settings: `APP_ENV=production`, `AUTH_ENABLED=true`, `ADMIN_USERNAME`, `CORS_ORIGINS`, `DATABASE_SSL_MODE=verify_identity`, pool/time-out settings, token/lockout settings, and optional assistant provider/model/base URL.

Frontend build setting: `VITE_API_BASE_URL=https://<container-app-hostname>`.

## Controlled launch sequence

1. Confirm student-offer eligibility/expiry, choose one low-cost supported region, create budget alerts, and record live Pricing Calculator estimates.
2. After approval, provision registry, MySQL, Container Apps, and Static Web Apps with least privilege and platform HTTPS.
3. Create empty database/users. Apply `alembic upgrade head`; record `current` and `check`.
4. Freeze writes, copy the approved SQLite source, verify SHA-256, run the importer dry-run, and approve its report.
5. Perform the one-time import with explicit hash/target confirmations. Retain JSON evidence and an immediate MySQL backup/export.
6. Deploy the backend with secret references. Verify `/health`, auth, database TLS, inventory/lots/sales, LSTM, XGBoost, optimizer, and assistant-disabled behavior.
7. Build the frontend with the final HTTPS API URL; deploy and verify login and direct `/assistant` and `/forecast` navigation.
8. Verify exact CORS, no public production API docs, and no secrets in image history, logs, JS bundles, or deployment output.
9. Open demo access only after all gates pass. Monitor errors, latency/cold starts, replica/memory pressure, DB connections/storage, auth lockouts, and spend.

## Rollback

- Keep the approved SQLite source and migration report immutable.
- Import failures roll back automatically. Before launch, recreate only an explicitly approved target and rerun from the source manifest.
- Use Container Apps revisions/traffic controls for backend rollback; redeploy the previous known-good Static Web Apps artifact for frontend regression.
- MySQL remains authoritative after public writes begin. Stop writes and take an export/restore point before recovery; never return to stale SQLite.
- Record image digests, non-secret configuration names, Alembic revision, and test evidence per release.

## Cost assumptions and controls

- Static Web Apps Free has no SLA and suits a university demo within bandwidth/build quotas.
- Container Apps Consumption can scale to zero and has a monthly free grant. Model/image initialization may cause cold starts, so this deliberately trades latency for cost.
- Azure for Students currently advertises 12-month allowances for one MySQL Flexible Server B1ms (750 hours plus 32 GiB storage/backup) and one Standard Container Registry, subject to eligibility/region.
- After allowances expire or if ineligible, MySQL and the registry recur. Container Apps compute/logs can also exceed free grants. Confirm live regional prices first.
- Limit backend to one replica initially, limit log volume/retention, avoid HA/private endpoints until justified, remove unused images, and alert at 50%, 80%, and 100% of the intended monthly budget.
