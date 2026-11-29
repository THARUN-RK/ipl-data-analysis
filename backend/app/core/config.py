"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Centralized SaaS backend settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "IPL Franchise Intelligence Platform"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # PostgreSQL in production/Docker; SQLite fallback for local dev/CI without Postgres
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'ipl_saas.db').as_posix()}"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Security / JWT
    JWT_SECRET_KEY: str = "dev-only-change-this-secret-key-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5000",
    ]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
