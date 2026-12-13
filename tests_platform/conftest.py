"""Fixtures for the authenticated platform test suite."""

from __future__ import annotations

import re
from typing import Any

import pytest

from platform_app import create_platform_app
from platform_app.extensions import db
from platform_app.models import ApiToken, Membership, User, Workspace
from platform_app.security import hash_api_token, hash_password


@pytest.fixture
def db_url(tmp_path):
    return f"sqlite:///{tmp_path / 'platform-test.db'}"


@pytest.fixture
def app(db_url):
    application = create_platform_app(
        {
            "TESTING": True,
            "DATABASE_URL": db_url,
            "LOG_LEVEL": "ERROR",
            "SESSION_COOKIE_SECURE": False,
            "WORKER_ENABLED": False,
        }
    )
    with application.app_context():
        db.create_all()
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client) -> str:
    html = client.get("/register").data.decode()
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def register(client, name: str, email: str, password: str = "StrongPass123!") -> Any:
    return client.post(
        "/register",
        data={
            "csrf_token": csrf(client),
            "name": name,
            "email": email,
            "password": password,
        },
        follow_redirects=True,
    )


def login(client, email: str, password: str = "StrongPass123!") -> Any:
    return client.post(
        "/login",
        data={
            "csrf_token": csrf(client),
            "email": email,
            "password": password,
        },
        follow_redirects=True,
    )


@pytest.fixture
def user_a(app):
    with app.app_context():
        user = User(
            email="a@example.com", name="Alice", password_hash=hash_password("StrongPass123!")
        )
        db.session.add(user)
        db.session.commit()
        workspace = Workspace(name="A workspace", slug="a-workspace", owner_id=user.id)
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        db.session.commit()
        return {"id": user.id, "workspace_id": workspace.id}


@pytest.fixture
def user_b(app):
    with app.app_context():
        user = User(
            email="b@example.com", name="Bob", password_hash=hash_password("StrongPass123!")
        )
        db.session.add(user)
        db.session.commit()
        workspace = Workspace(name="B workspace", slug="b-workspace", owner_id=user.id)
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        db.session.commit()
        return {"id": user.id, "workspace_id": workspace.id}


@pytest.fixture
def api_token(app, user_a):
    with app.app_context():
        plain = "test-token-abcdefghijklmnop"
        db.session.add(
            ApiToken(user_id=user_a["id"], name="test", token_hash=hash_api_token(plain))
        )
        db.session.commit()
    return plain
