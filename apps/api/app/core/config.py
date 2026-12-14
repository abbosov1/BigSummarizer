"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "BigSummarizer"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    frontend_url: str = "http://localhost:3000"
    cors_origins: str = "http://localhost:3000"

    jwt_secret_key: str = "dev-insecure-secret-change-in-production-64-chars-minimum-0000"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7

    database_url: str = (
        "postgresql+asyncpg://bigsummarizer:bigsummarizer_dev_password@localhost:55432/bigsummarizer"
    )
    redis_url: str = "redis://localhost:6385/0"

    storage_root: Path = Path("./storage")
    max_upload_size_mb: int = 50
    ai_offline_mode: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
