from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher

from app.core.configuration import settings
from app.core.security import create_access_token, login_attempt_limiter
from tests.test_stockwise import client


TEST_USERNAME = "manager-test"
TEST_PASSWORD = "a-test-password-with-entropy"
TEST_SIGNING_KEY = "test-only-signing-key-with-at-least-32-characters"
TEST_PASSWORD_HASH = PasswordHasher().hash(TEST_PASSWORD)


@pytest.fixture(autouse=True)
def configured_authentication(monkeypatch):
    login_attempt_limiter.clear_all()
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "admin_username", TEST_USERNAME)
    monkeypatch.setattr(settings, "admin_password_hash", TEST_PASSWORD_HASH)
    monkeypatch.setattr(settings, "jwt_signing_key", TEST_SIGNING_KEY)
    monkeypatch.setattr(settings, "access_token_expire_minutes", 15)
    yield
    login_attempt_limiter.clear_all()


def _login():
    return client.post(
        "/api/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )


def test_successful_authentication_and_protected_request():
    response = _login()
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert response.headers["cache-control"] == "no-store"

    protected = client.get(
        "/api/ingredients",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert protected.status_code == 200, protected.text


def test_invalid_credentials_are_rejected():
    response = client.post(
        "/api/auth/login",
        json={"username": TEST_USERNAME, "password": "incorrect-password"},
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password."}
    assert "access_token" not in response.text


def test_protected_endpoint_rejects_missing_and_invalid_tokens():
    missing = client.get("/api/ingredients")
    invalid = client.get(
        "/api/ingredients", headers={"Authorization": "Bearer not-a-valid-token"}
    )
    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"


def test_expired_access_token_is_rejected():
    expired_token, _ = create_access_token(
        TEST_USERNAME,
        now=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    response = client.get(
        "/api/ingredients",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_repeated_failures_are_rate_limited(monkeypatch):
    monkeypatch.setattr(settings, "auth_max_failed_attempts", 2)
    for _ in range(2):
        assert client.post(
            "/api/auth/login",
            json={"username": TEST_USERNAME, "password": "incorrect-password"},
        ).status_code == 401

    limited = client.post(
        "/api/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_health_remains_public_and_minimal():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
