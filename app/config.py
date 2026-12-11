"""Environment-based configuration for CloudTaskOps.

All runtime settings come from environment variables so the same code can run
locally, in Docker, in Kubernetes and on Render without code changes. The
``load_config`` function is the single place where defaults are defined.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    """Read a boolean environment variable (1/true/yes/on mean True)."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    """Read an integer environment variable, falling back to ``default``."""
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    """Immutable configuration container.

    Attribute names are upper-case so they can be loaded directly into
    ``Flask.config`` with ``app.config.update(asdict(config))``.
    """

    SECRET_KEY: str = "dev-only-insecure-secret-change-me"
    DATABASE_PATH: str = str(PROJECT_ROOT / "instance" / "cloudtaskops.db")
    DEBUG: bool = False
    TESTING: bool = False
    LOG_LEVEL: str = "INFO"
    MAX_CONTENT_LENGTH: int = 1024 * 1024  # 1 MiB request bodies
    CSRF_ENABLED: bool = True
    API_KEY: str | None = None
    DEMO_MODE: bool = False
    SEED_DEMO_DATA: bool = True
    METRICS_ENABLED: bool = True
    SECURE_HEADERS_ENABLED: bool = True
    # Cookie flags are explicit rather than relying on Flask defaults.
    # SESSION_COOKIE_SECURE is auto-detected from the (proxy-aware) request
    # scheme unless SESSION_COOKIE_SECURE_AUTO is disabled; see middleware.py.
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_SECURE_AUTO: bool = True
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"


def load_config(overrides: dict[str, Any] | None = None) -> Config:
    """Build a :class:`Config` from the environment, then apply overrides."""
    # An explicitly supplied SESSION_COOKIE_SECURE wins over auto-detection.
    secure_cookie_explicit = os.getenv("SESSION_COOKIE_SECURE") is not None
    config = Config(
        SECRET_KEY=os.getenv("SECRET_KEY", Config.SECRET_KEY),
        DATABASE_PATH=os.getenv("DATABASE_PATH", Config.DATABASE_PATH),
        DEBUG=_env_bool("FLASK_DEBUG", False),
        TESTING=_env_bool("FLASK_TESTING", False),
        LOG_LEVEL=os.getenv("LOG_LEVEL", "INFO").upper(),
        MAX_CONTENT_LENGTH=_env_int("MAX_CONTENT_LENGTH", 1024 * 1024),
        CSRF_ENABLED=_env_bool("CSRF_ENABLED", True),
        API_KEY=os.getenv("API_KEY") or None,
        DEMO_MODE=_env_bool("DEMO_MODE", False),
        SEED_DEMO_DATA=_env_bool("SEED_DEMO_DATA", True),
        METRICS_ENABLED=_env_bool("METRICS_ENABLED", True),
        SECURE_HEADERS_ENABLED=_env_bool("SECURE_HEADERS_ENABLED", True),
        SESSION_COOKIE_SECURE=_env_bool("SESSION_COOKIE_SECURE", False),
        SESSION_COOKIE_SECURE_AUTO=_env_bool(
            "SESSION_COOKIE_SECURE_AUTO", not secure_cookie_explicit
        ),
        SESSION_COOKIE_HTTPONLY=_env_bool("SESSION_COOKIE_HTTPONLY", True),
        SESSION_COOKIE_SAMESITE=os.getenv("SESSION_COOKIE_SAMESITE", "Lax").strip() or "Lax",
    )
    return replace(config, **overrides) if overrides else config


def to_flask_config(config: Config) -> dict[str, Any]:
    """Convert a :class:`Config` to a dictionary for ``Flask.config.update``."""
    return asdict(config)
