from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str | None = None
    research_release: str = "P5"
    p10_read_url: str | None = None
    migration_database_url: str | None = None
    jwt_secret: str | None = None
    jwt_issuer: str = "arabian-horse-api"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    registration_open: bool = False
    frontend_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    storage_dir: str = "../data/private-files"
    environment: str = "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
