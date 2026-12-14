"""Verify the zero-cost public read-only demonstration mode."""

from __future__ import annotations

import tempfile

from platform_app import create_platform_app
from platform_cli import seed_public_demo


def demo_app():
    url = "sqlite:///" + tempfile.mktemp(suffix=".db")
    app = create_platform_app(
        {
            "TESTING": True,
            "DATABASE_URL": url,
            "PUBLIC_DEMO": True,
            "REGISTRATION_ENABLED": False,
            "SESSION_COOKIE_SECURE": False,
            "LOG_LEVEL": "ERROR",
        }
    )
    # Seed the same data the public start command seeds.
    import platform_cli

    platform_cli.app = app
    seed_public_demo()
    return app


def test_public_demo_dashboard_is_readable_without_login():
    app = demo_app()
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    body = response.data.decode()
    assert "Public demonstration" in body
    assert "Public Demo" in body
    assert "Captured demo check" in body


def test_public_demo_blocks_all_mutations():
    app = demo_app()
    client = app.test_client()
    for method, path in [
        ("post", "/api/v1/tasks"),
        ("post", "/tasks"),
        ("post", "/settings"),
        ("post", "/api/v1/webhooks/github"),
        ("delete", "/api/v1/tasks/1"),
    ]:
        response = getattr(client, method)(path, json={} if path.startswith("/api/") else {})
        assert response.status_code == 403, (method, path, response.status_code)
        assert response.get_json()["error"]["code"] == "read_only"


def test_public_demo_blocks_registration_and_admin():
    app = demo_app()
    client = app.test_client()
    assert client.get("/register").status_code == 403
    assert client.get("/admin").status_code == 403
    assert client.get("/api/v1/docs").status_code == 403
    assert client.get("/api/v1/openapi.json").status_code == 403


def test_public_demo_readable_pages():
    app = demo_app()
    client = app.test_client()
    for path in [
        "/workspaces",
        "/workspaces/1/projects",
        "/workspaces/1/tasks",
        "/workspaces/1/board",
        "/workspaces/1/incidents",
        "/workspaces/1/services",
        "/workspaces/1/deployments",
        "/workspaces/1/monitoring",
        "/workspaces/1/automation",
        "/workspaces/1/reports",
        "/workspaces/1/audit",
        "/workspaces/1/team",
        "/notifications",
        "/settings",
    ]:
        response = client.get(path)
        assert response.status_code == 200, (path, response.status_code)
