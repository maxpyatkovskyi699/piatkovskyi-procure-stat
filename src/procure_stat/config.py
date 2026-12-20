from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application Settings
    environment: Literal["development", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    data_path: str = "data/procurements.jsonl"
    high_value_threshold: float = 1_000_000.0
    batch_size: int = 500
    api_token: str = ""
    db_path: Path = Path("procure_stat.db")
    database_url: str | None = None
    database_url_unpooled: str | None = None

    # Session Settings
    session_secret_key: str = ""
    session_max_age: int = 43_200
    session_https_only: bool = False

    # Login Security Settings
    max_failed_login_attempts: int = Field(default=5, ge=1)
    login_lock_duration_minutes: int = Field(default=5, ge=1)

    # Prozorro API Settings
    prozorro_api_base_url: HttpUrl = HttpUrl("https://public-api.prozorro.gov.ua/api/2.5")
    prozorro_timeout: float = Field(default=30.0, gt=0)
    prozorro_requests_per_second: float = Field(default=5.0, gt=0)
    prozorro_sync_max_pages: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.environment == "production" and not self.session_secret_key.strip():
            raise ValueError("SESSION_SECRET_KEY is required in production.")
        return self


def mask(secret: str) -> str:
    """Leaves only the last four characters visible."""
    if len(secret) <= 12:
        return "****"
    return "*" * (len(secret) - 4) + secret[-4:]


settings = Settings()
