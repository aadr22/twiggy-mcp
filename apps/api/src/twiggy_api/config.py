"""Runtime settings loaded from environment / .env."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../../.env", ".env"), extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./twiggy.db"
    jwt_secret: str = "dev-only-change-me-dev-only-change-me"
    jwt_ttl_hours: int = 24 * 7
    confirmation_ttl_seconds: int = 600
    high_value_threshold_inr: int = 2000
    # Order simulator: simulated minutes per real minute (10 => a 40 min order completes in 4 min).
    sim_speed: float = 10.0
    gemini_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
