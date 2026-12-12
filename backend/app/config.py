from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings read from environment variables and an optional `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "NadNebo"
    database_url: str = "postgresql+psycopg://nadnebo:nadnebo@db:5432/nadnebo"

    jwt_secret: str = "dev-insecure-secret"
    jwt_expire_days: int = 7
    cookie_secure: bool = False

    http_user_agent: str = "NadNebo-coursework/0.1"
    celestrak_base_url: str = "https://celestrak.org/NORAD/elements/gp.php"
    open_meteo_base_url: str = "https://api.open-meteo.com/v1/forecast"

    # JPL DE421 for the Moon (F13); downloaded here on first use if missing (SPEC §4).
    ephemeris_dir: str = "data/ephemeris"

    scheduler_enabled: bool = True

    # Used by `make seed` only: the administrator account and the demo accounts' password.
    admin_email: str | None = None
    admin_password: str | None = None
    demo_password: str | None = None

    # Uploaded photos; a Docker volume in docker-compose.yml.
    media_dir: str = "/data/media"


@lru_cache
def get_settings() -> Settings:
    return Settings()
