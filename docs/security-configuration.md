# StockWise production security configuration

StockWise uses one environment-configured restaurant-manager identity. It does not create an administrator table or store a plaintext password.

## Administrator credentials

From the backend environment, generate an Argon2 password hash interactively:

```bash
python -m scripts.generate_admin_password_hash
```

Store the resulting hash as `ADMIN_PASSWORD_HASH` in the deployment secret store. Store the chosen username as `ADMIN_USERNAME`. Generate a separate high-entropy signing secret and store it as `JWT_SIGNING_KEY`. Never put the administrator password, its hash, or the signing key in a frontend variable, image, repository file, or build log.

Production requires `AUTH_ENABLED=true`. Access tokens are short lived and held only in frontend memory, so refreshing the page or signing out requires another login.

## Required production settings

- `APP_ENV`
- `AUTH_ENABLED`
- `ADMIN_USERNAME`
- `ADMIN_PASSWORD_HASH`
- `JWT_SIGNING_KEY`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `CORS_ORIGINS`
- `DATABASE_URL`
- `DATABASE_SSL_MODE`

The existing database pool, TLS CA, and optional assistant settings remain environment-configurable. `CORS_ORIGINS` is a comma-separated list of exact HTTPS frontend origins without paths. Wildcards and HTTP production origins are rejected.

The backend refuses production startup if authentication is disabled, the Argon2 hash is invalid, the signing key is missing or too short, or CORS is insecure. Interactive API documentation is disabled in production; `/health` remains public and returns only a status value.

## Login throttling

Failed logins are limited per client address using `AUTH_MAX_FAILED_ATTEMPTS`, `AUTH_FAILURE_WINDOW_SECONDS`, and `AUTH_LOCKOUT_SECONDS`. The limiter is intentionally in memory for a one-replica university demonstration deployment. Use a shared limiter before scaling the API to multiple replicas.
