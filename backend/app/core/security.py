from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
try:
    from argon2.exceptions import InvalidHashError
except ImportError:  # argon2-cffi < 23.1 used the shorter public name
    from argon2.exceptions import InvalidHash as InvalidHashError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.configuration import Settings, settings


TOKEN_ALGORITHM = "HS256"
TOKEN_ISSUER = "stockwise"
_password_hasher = PasswordHasher()
_bearer = HTTPBearer(auto_error=False)
# This is deliberately not an account credential. It equalizes the password-hash
# work performed for unknown usernames and valid usernames.
_dummy_password_hash = _password_hasher.hash(secrets.token_urlsafe(32))


@dataclass(frozen=True)
class AdminPrincipal:
    username: str
    role: str = "restaurant-manager"


class LoginAttemptLimiter:
    """Small in-memory limiter for a single demo deployment replica."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> int:
        now = self._clock()
        with self._lock:
            locked_until = self._locked_until.get(key, 0)
            if locked_until <= now:
                self._locked_until.pop(key, None)
                return 0
            return max(1, int(locked_until - now + 0.999))

    def record_failure(self, key: str) -> int:
        now = self._clock()
        window_start = now - settings.auth_failure_window_seconds
        with self._lock:
            failures = self._failures[key]
            while failures and failures[0] < window_start:
                failures.popleft()
            failures.append(now)
            if len(failures) >= settings.auth_max_failed_attempts:
                locked_until = now + settings.auth_lockout_seconds
                self._locked_until[key] = locked_until
                failures.clear()
                return settings.auth_lockout_seconds
            return 0

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._failures.clear()
            self._locked_until.clear()


login_attempt_limiter = LoginAttemptLimiter()


def validate_security_configuration(configuration: Settings = settings) -> None:
    origins = configuration.allowed_cors_origins()
    if "*" in origins:
        raise RuntimeError("CORS_ORIGINS must list explicit origins; wildcard origins are not allowed.")

    if not configuration.is_production:
        return

    errors: list[str] = []
    if not configuration.auth_enabled:
        errors.append("AUTH_ENABLED must be true")
    if not configuration.admin_username.strip():
        errors.append("ADMIN_USERNAME is required")
    try:
        _password_hasher.check_needs_rehash(configuration.admin_password_hash)
    except InvalidHashError:
        errors.append("ADMIN_PASSWORD_HASH must contain a valid Argon2 password hash")
    if len(configuration.jwt_signing_key) < 32 or configuration.jwt_signing_key == "change-me":
        errors.append("JWT_SIGNING_KEY must be a unique secret of at least 32 characters")
    if not origins:
        errors.append("CORS_ORIGINS must contain the frontend origin")
    elif any(not origin.startswith("https://") for origin in origins):
        errors.append("production CORS_ORIGINS must use HTTPS")
    if errors:
        raise RuntimeError("Insecure production configuration: " + "; ".join(errors))


def verify_admin_credentials(username: str, password: str) -> bool:
    configured_username = settings.admin_username.strip()
    username_matches = bool(configured_username) and secrets.compare_digest(username, configured_username)
    selected_hash = settings.admin_password_hash if username_matches else _dummy_password_hash
    try:
        password_matches = _password_hasher.verify(selected_hash, password)
    except (VerificationError, InvalidHashError):
        password_matches = False
    return username_matches and password_matches


def create_access_token(username: str, now: datetime | None = None) -> tuple[str, int]:
    issued_at = now or datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    expires_at = issued_at + expires_delta
    payload = {
        "sub": username,
        "role": "restaurant-manager",
        "iss": TOKEN_ISSUER,
        "iat": issued_at,
        "exp": expires_at,
        "jti": str(uuid4()),
    }
    token = jwt.encode(payload, settings.jwt_signing_key, algorithm=TOKEN_ALGORITHM)
    return token, int(expires_delta.total_seconds())


def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> AdminPrincipal:
    if not settings.auth_enabled and not settings.is_production:
        return AdminPrincipal(username="local-development")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _authentication_error()
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_signing_key,
            algorithms=[TOKEN_ALGORITHM],
            issuer=TOKEN_ISSUER,
            options={"require": ["exp", "iat", "iss", "sub", "role"]},
        )
    except jwt.PyJWTError as exc:
        raise _authentication_error() from exc
    if payload.get("role") != "restaurant-manager" or payload.get("sub") != settings.admin_username:
        raise _authentication_error()
    return AdminPrincipal(username=payload["sub"])


def _authentication_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
