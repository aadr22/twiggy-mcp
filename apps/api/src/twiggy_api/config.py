"""Runtime settings loaded from environment / .env."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../../.env", ".env"), extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./twiggy.db"
    jwt_secret: str = "dev-only-change-me-dev-only-change-me"  # overridden in prod
    jwt_ttl_hours: int = 24
    confirmation_ttl_seconds: int = 600
    high_value_threshold_inr: int = 2000
    # Order simulator: simulated minutes per real minute (10 => a 40 min order completes in 4 min).
    sim_speed: float = 10.0
    # Off lets reviewers order at any hour; the is_open flag (closed restaurants) is always enforced.
    enforce_opening_hours: bool = True
    gemini_api_key: str = ""
    render: bool = False  # Render sets RENDER=true itself
    # Shared with the website, so its server can say which visitor a request is for (ratelimit.client_ip).
    web_proxy_secret: str = ""


DEV_SECRET = "dev-only-change-me-dev-only-change-me"
EXAMPLE_SECRET = "change-me-to-32-plus-random-bytes-please"  # .env.example


def check_secret(settings: Settings) -> Settings:
    """Anyone can read the two secrets in this repo, and could sign in as any user with them."""
    live = settings.render or settings.database_url.startswith("postgres")
    if live and (settings.jwt_secret in (DEV_SECRET, EXAMPLE_SECRET) or len(settings.jwt_secret) < 32):
        raise RuntimeError("Set JWT_SECRET to 32+ random bytes of your own before running in production.")
    return settings


@lru_cache
def get_settings() -> Settings:
    return check_secret(Settings())
