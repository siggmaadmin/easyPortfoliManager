"""
Application configuration via Pydantic Settings.
All values are loaded from environment variables or a .env file,
with sensible defaults for local development.
"""

from __future__ import annotations

import secrets
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for easyPortfolioManager backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Database ──────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./portfolio.db"

    # ── JWT / Auth ────────────────────────────────────────────────────
    SECRET_KEY: str = secrets.token_urlsafe(64)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # ── Broker API keys ───────────────────────────────────────────────
    PLAID_CLIENT_ID: Optional[str] = None
    PLAID_SECRET: Optional[str] = None
    GROWW_API_KEY: Optional[str] = None
    ZERODHA_API_KEY: Optional[str] = None
    BREEZE_API_KEY: Optional[str] = None

    # ── Market data providers ─────────────────────────────────────────
    POLYGON_API_KEY: Optional[str] = None
    ALPHA_VANTAGE_KEY: Optional[str] = None

    # ── Notification services ─────────────────────────────────────────
    SENDGRID_API_KEY: Optional[str] = None
    FIREBASE_KEY: Optional[str] = None
    TWILIO_SID: Optional[str] = None
    TWILIO_TOKEN: Optional[str] = None

    # ── AI / LLM providers ────────────────────────────────────────────
    GROQ_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None

    # ── Crypto ────────────────────────────────────────────────────────
    COINGECKO_API_KEY: Optional[str] = None

    # ── Alert thresholds ──────────────────────────────────────────────
    ALERT_PRICE_CHANGE: float = 0.10   # 10 % price swing
    ALERT_METRIC_SHIFT: float = 0.20   # 20 % metric shift

    # ── Supported markets ─────────────────────────────────────────────
    MARKET_OPTIONS: List[str] = ["US", "India"]

    # ── Redis / Celery ────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── Sentry ────────────────────────────────────────────────────────
    SENTRY_DSN: Optional[str] = None

    # ── Server ────────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"


# Singleton – import this everywhere
settings = Settings()


def get_settings() -> Settings:
    """FastAPI dependency / utility to retrieve the settings singleton."""
    return settings
