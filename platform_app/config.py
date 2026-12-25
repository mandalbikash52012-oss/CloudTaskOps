"""Configuration for the authenticated CloudTaskOps platform.

The public read-only demo keeps using ``app/``. This module configures the new
authenticated application, which can run on SQLite locally/tests and PostgreSQL
when DATABASE_URL is provided.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, replace
from datetime import timedelta
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class PlatformConfig:
    SECRET_KEY: str = "dev-only-insecure-platform-secret-change-me"
    DATABASE_URL: str = f"sqlite:///{PROJECT_ROOT / 'instance' / 'platform.db'}"
    TESTING: bool = False
    LOG_LEVEL: str = "INFO"
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = False
    PERMANENT_SESSION_LIFETIME: timedelta = timedelta(hours=8)
    MAX_CONTENT_LENGTH: int = 1024 * 1024
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: dict[str, Any] | None = None
    GITHUB_WEBHOOK_SECRET: str | None = None
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None
    MONITOR_INTERVAL_SECONDS: int = 60
    MONITOR_TIMEOUT_SECONDS: int = 5
    MONITOR_MAX_CONCURRENCY: int = 4
    WORKER_POLL_SECONDS: int = 10
    WORKER_ENABLED: bool = False
    MAX_LOGIN_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15
    REGISTRATION_ENABLED: bool = True
    WEBHOOK_WORKSPACE_ID: int | None = None
    PUBLIC_DEMO: bool = False
    PUBLIC_DEMO_EMAIL: str = "public-demo@cloudtaskops.local"
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    # Incident severity escalation threshold and data-retention window (days).
    ESCALATION_MINUTES: int = 60
    RETENTION_DAYS: int = 90
    RETENTION_ENABLED: bool = True


def load_config(overrides: dict[str, Any] | None = None) -> PlatformConfig:
    config = PlatformConfig(
        SECRET_KEY=os.getenv("PLATFORM_SECRET_KEY", PlatformConfig.SECRET_KEY),
        DATABASE_URL=os.getenv("DATABASE_URL", PlatformConfig.DATABASE_URL),
        TESTING=_bool("PLATFORM_TESTING", False),
        LOG_LEVEL=os.getenv("LOG_LEVEL", "INFO").upper(),
        SESSION_COOKIE_SECURE=_bool("SESSION_COOKIE_SECURE", False),
        GITHUB_WEBHOOK_SECRET=os.getenv("GITHUB_WEBHOOK_SECRET") or None,
        SMTP_HOST=os.getenv("SMTP_HOST") or None,
        SMTP_PORT=int(os.getenv("SMTP_PORT", "587")),
        SMTP_USER=os.getenv("SMTP_USER") or None,
        SMTP_PASSWORD=os.getenv("SMTP_PASSWORD") or None,
        SMTP_FROM=os.getenv("SMTP_FROM") or None,
        MONITOR_INTERVAL_SECONDS=int(os.getenv("MONITOR_INTERVAL_SECONDS", "60")),
        MONITOR_TIMEOUT_SECONDS=int(os.getenv("MONITOR_TIMEOUT_SECONDS", "5")),
        MONITOR_MAX_CONCURRENCY=int(os.getenv("MONITOR_MAX_CONCURRENCY", "4")),
        WORKER_POLL_SECONDS=int(os.getenv("WORKER_POLL_SECONDS", "10")),
        WORKER_ENABLED=_bool("WORKER_ENABLED", False),
        ESCALATION_MINUTES=int(os.getenv("ESCALATION_MINUTES", "60")),
        RETENTION_DAYS=int(os.getenv("RETENTION_DAYS", "90")),
        RETENTION_ENABLED=_bool("RETENTION_ENABLED", True),
        REGISTRATION_ENABLED=_bool("REGISTRATION_ENABLED", True),
        WEBHOOK_WORKSPACE_ID=int(os.getenv("WEBHOOK_WORKSPACE_ID", "0")) or None,
        PUBLIC_DEMO=_bool("PUBLIC_DEMO", False),
        PUBLIC_DEMO_EMAIL=os.getenv("PUBLIC_DEMO_EMAIL", PlatformConfig.PUBLIC_DEMO_EMAIL),
        GEMINI_API_KEY=os.getenv("GEMINI_API_KEY") or None,
        GEMINI_MODEL=os.getenv("GEMINI_MODEL", PlatformConfig.GEMINI_MODEL),
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    )
    return replace(config, **overrides) if overrides else config


def to_flask_config(config: PlatformConfig) -> dict[str, Any]:
    return asdict(config)
