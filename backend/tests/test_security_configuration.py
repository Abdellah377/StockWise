import pytest
from argon2 import PasswordHasher

from app.core.configuration import Settings
from app.core.security import validate_security_configuration
from tests.test_stockwise import client


def _production_settings(**overrides):
    values = {
        "app_env": "production",
        "auth_enabled": True,
        "admin_username": "restaurant-manager",
        "admin_password_hash": PasswordHasher().hash("test-only-password"),
        "jwt_signing_key": "a-unique-production-key-longer-than-32-characters",
        "cors_origins": "https://stockwise.example.test",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    "override",
    [
        {"auth_enabled": False},
        {"admin_username": ""},
        {"admin_password_hash": "plaintext-is-not-allowed"},
        {"jwt_signing_key": "change-me"},
        {"cors_origins": "*"},
        {"cors_origins": "http://stockwise.example.test"},
    ],
)
def test_production_rejects_insecure_authentication_and_cors(override):
    with pytest.raises(RuntimeError, match="Insecure production configuration|wildcard"):
        validate_security_configuration(_production_settings(**override))


def test_secure_production_configuration_is_accepted():
    validate_security_configuration(_production_settings())


def test_cors_allows_configured_frontend_authorization_preflight_only():
    allowed = client.options(
        "/api/ingredients",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )
    rejected = client.options(
        "/api/ingredients",
        headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-credentials" not in allowed.headers
    assert "access-control-allow-origin" not in rejected.headers
