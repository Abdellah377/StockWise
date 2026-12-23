from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _env_file() -> str | None:
    here = Path(__file__).resolve()
    for candidate in (here.parents[2] / ".env", here.parents[3] / ".env"):
        if candidate.is_file():
            return str(candidate)
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file(),
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "StockWise"
    app_env: str = "development"
    # Local sqlite avoids opening the teammate's MySQL database by accident.
    # Set DATABASE_URL to the MySQL URL when that server should be used.
    database_url: str = Field(default="sqlite:///./stockwise_integrated.db")
    database_pool_size: int = Field(default=5, ge=1)
    database_max_overflow: int = Field(default=5, ge=0)
    database_pool_timeout_seconds: int = Field(default=30, ge=1)
    database_pool_recycle_seconds: int = Field(default=1800, ge=1)
    database_connect_timeout_seconds: int = Field(default=10, ge=1)
    database_read_timeout_seconds: int = Field(default=30, ge=1)
    database_write_timeout_seconds: int = Field(default=30, ge=1)
    database_ssl_mode: Literal["disabled", "required", "verify_ca", "verify_identity"] = "disabled"
    database_ssl_ca: str = ""
    cors_origins: str = "http://localhost:3000"
    auth_enabled: bool = False
    admin_username: str = ""
    admin_password_hash: str = ""
    jwt_signing_key: str = ""
    access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    auth_max_failed_attempts: int = Field(default=5, ge=1, le=20)
    auth_failure_window_seconds: int = Field(default=900, ge=60, le=3600)
    auth_lockout_seconds: int = Field(default=900, ge=60, le=3600)
    # A single environment is the portable default. Existing Windows installs
    # can keep overriding either interpreter through their local .env file.
    # lstm_python runs the V6 LSTM (PyTorch); xgb_python runs XGBoost.
    lstm_python: str = sys.executable
    xgb_python: str = sys.executable
    # V6 is the only demand model. The environment decides where its history
    # comes from. "operational" uses real restaurant records and requires a
    # configured V6 store identity plus complete customer/consumption history.
    # "simulation" explicitly uses the synthetic SIM001 dataset and can never
    # be saved as an operational prediction or drive a purchase recommendation.
    forecast_data_source: Literal["operational", "simulation"] = "operational"
    forecast_store_id: str = ""
    # The assistant calls a tool-capable chat API. Leave these empty until a provider is chosen.
    assistant_provider: str = ""
    assistant_model: str = ""
    assistant_api_key: str = ""
    assistant_base_url: str = ""
    assistant_request_timeout_seconds: int = Field(default=90, ge=10, le=300)
    assistant_max_retries: int = Field(default=1, ge=0, le=3)
    assistant_max_output_tokens: int = Field(default=700, ge=100, le=4000)
    assistant_temperature: float = Field(default=0.2, ge=0.0, le=1.0)

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    def allowed_cors_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
