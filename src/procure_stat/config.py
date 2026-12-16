from pathlib import Path

from pydantic import HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application Settings
    debug: bool = False
    log_level: str = "INFO"
    data_path: str = "data/procurements.jsonl"
    high_value_threshold: float = 1_000_000.0
    batch_size: int = 500
    api_token: str = ""
    db_path: Path = Path("procure_stat.db")

    # Session Settings
    session_secret_key: str = ""
    session_max_age: int = 43_200
    session_https_only: bool = False

    # Prozorro API Settings
    prozorro_api_base_url: HttpUrl = HttpUrl("https://public-api.prozorro.gov.ua/api/2.5")
    prozorro_timeout: int = 30


def mask(secret: str) -> str:
    """Leaves only the last four characters visible."""
    if len(secret) <= 4:
        return "****"
    return "*" * (len(secret) - 4) + secret[-4:]


settings = Settings()
