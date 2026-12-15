from __future__ import annotations

from pathlib import Path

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
    secret_key: str = "change-me"
    cors_origins: str = "http://localhost:3000"
    lstm_python: str = r"C:\Users\Gigabyte\anaconda3\envs\pytorch-ids\python.exe"
    xgb_python: str = r"C:\Users\Gigabyte\anaconda3\python.exe"
    # The assistant calls a tool-capable chat API. Leave these empty until a provider is chosen.
    assistant_provider: str = ""
    assistant_model: str = ""
    assistant_api_key: str = ""
    assistant_base_url: str = ""


settings = Settings()
