"""Shared pytest fixtures.

Each test gets its own temporary SQLite database, so tests are independent and
never touch the real application database.
"""

from __future__ import annotations

import pytest

from app import create_app

BASE_CONFIG = {
    "TESTING": True,
    "DEBUG": False,
    "LOG_LEVEL": "WARNING",
    "SECRET_KEY": "test-only-secret-key",
    "SEED_DEMO_DATA": True,
    "DEMO_MODE": False,
    "CSRF_ENABLED": False,
    "API_KEY": None,
}


@pytest.fixture
def db_path(tmp_path):
    """Absolute path to an isolated database file for one test."""
    return str(tmp_path / "cloudtaskops-test.db")


@pytest.fixture
def app(db_path):
    """Application configured for testing with seeded sample data."""
    return create_app({**BASE_CONFIG, "DATABASE_PATH": db_path})


@pytest.fixture
def client(app):
    """Flask test client for the standard test application."""
    return app.test_client()


@pytest.fixture
def empty_app(db_path):
    """Application whose database starts completely empty."""
    return create_app({**BASE_CONFIG, "DATABASE_PATH": db_path, "SEED_DEMO_DATA": False})


@pytest.fixture
def empty_client(empty_app):
    return empty_app.test_client()


@pytest.fixture
def secured_app(db_path):
    """Application with CSRF protection and API-key access control enabled."""
    return create_app(
        {
            **BASE_CONFIG,
            "DATABASE_PATH": db_path,
            "CSRF_ENABLED": True,
            "API_KEY": "test-api-key-123",
        }
    )


@pytest.fixture
def secured_client(secured_app):
    return secured_app.test_client()


@pytest.fixture
def demo_app(db_path):
    """Public read-only demonstration application."""
    return create_app(
        {
            **BASE_CONFIG,
            "DATABASE_PATH": db_path,
            "DEMO_MODE": True,
        }
    )


@pytest.fixture
def demo_client(demo_app):
    return demo_app.test_client()
