"""Email delivery is opt-in, preference-aware and locally testable."""

from __future__ import annotations

import logging
import re

from platform_app import api, notifications, web
from platform_app.extensions import db
from platform_app.models import (
    ApiToken,
    Membership,
    NotificationPreference,
    User,
)
from platform_app.security import hash_api_token, hash_password


def _csrf(client) -> str:
    html = client.get("/register").data.decode()
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def _login(client, email: str) -> None:
    response = client.post(
        "/login",
        data={"csrf_token": _csrf(client), "email": email, "password": "StrongPass123!"},
        follow_redirects=True,
    )
    assert response.status_code == 200


def _recipient(app, workspace_id: int, email: str) -> int:
    with app.app_context():
        user = User(email=email, name="Assignee", password_hash=hash_password("StrongPass123!"))
        db.session.add(user)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace_id, user_id=user.id, role="member"))
        db.session.add(NotificationPreference(user_id=user.id, email_task=True))
        db.session.commit()
        return int(user.id)


def test_send_email_is_noop_without_smtp_host(app, monkeypatch, caplog):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setattr(
        notifications.smtplib,
        "SMTP",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("SMTP must not be contacted")),
    )
    app.logger.setLevel("WARNING")
    monkeypatch.setattr(app.logger, "propagate", True)
    with caplog.at_level(logging.WARNING, logger="platform_app"):
        with app.app_context():
            assert notifications.send_email("subject", "body", "to@example.com") is False
    assert any(record.message == "email_skipped" for record in caplog.records)


def test_send_email_uses_configured_smtp_and_stdlib(app, monkeypatch):
    captured: dict[str, object] = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            captured["server"] = (host, port, timeout)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def starttls(self):
            captured["tls"] = True

        def login(self, username, password):
            captured["login"] = (username, password)

        def send_message(self, message):
            captured["message"] = message

    app.config.update(
        {
            "SMTP_HOST": "127.0.0.1",
            "SMTP_PORT": 1025,
            "SMTP_USER": "local-user",
            "SMTP_PASSWORD": "local-password",
            "SMTP_FROM": "platform@example.com",
        }
    )
    monkeypatch.setattr(notifications.smtplib, "SMTP", FakeSMTP)

    with app.app_context():
        assert notifications.send_email("Test subject", "Test body", ["one@example.com"]) is True
    assert captured["server"] == ("127.0.0.1", 1025, 10)
    assert captured["tls"] is True
    assert captured["login"] == ("local-user", "local-password")
    message = captured["message"]
    assert message["Subject"] == "Test subject"
    assert message["From"] == "platform@example.com"
    assert message["To"] == "one@example.com"
    assert "Test body" in message.get_content()


def test_preference_opt_out_skips_delivery(app, monkeypatch):
    app.config["SMTP_HOST"] = "127.0.0.1"
    with app.app_context():
        user = User(email="prefs@example.com", name="Prefs", password_hash="hash")
        db.session.add(user)
        db.session.commit()
        db.session.add(
            NotificationPreference(user_id=user.id, email_task=False, email_incident=True)
        )
        db.session.commit()
        user_id = int(user.id)

    calls: list[tuple] = []
    monkeypatch.setattr(notifications, "send_email", lambda *args: calls.append(args) or True)
    with app.app_context():
        assert notifications.send_pref_email(user_id, "email_task", "s", "b") is False
        assert calls == []
        assert notifications.send_pref_email(user_id, "email_incident", "s", "b") is True
        assert calls[-1][2] == ["prefs@example.com"]


def test_web_assignment_and_incident_creation_are_wired(app, client, user_a, monkeypatch):
    calls: list[tuple] = []
    monkeypatch.setattr(web, "send_pref_email", lambda *args: calls.append(args) or True)
    other_id = _recipient(app, user_a["workspace_id"], "web-assignee@example.com")
    _login(client, "a@example.com")
    workspace_id = user_a["workspace_id"]

    client.post(
        f"/workspaces/{workspace_id}/projects/new",
        data={"csrf_token": _csrf(client), "name": "Email project"},
        follow_redirects=True,
    )
    task = client.post(
        f"/workspaces/{workspace_id}/tasks/new",
        data={
            "csrf_token": _csrf(client),
            "title": "Email task",
            "project_id": 1,
            "assignee_id": other_id,
        },
        follow_redirects=True,
    )
    assert task.status_code == 200
    assert any(call[0] == other_id and call[1] == "email_task" for call in calls)

    incident = client.post(
        f"/workspaces/{workspace_id}/incidents/new",
        data={"csrf_token": _csrf(client), "title": "Email incident", "owner_id": other_id},
        follow_redirects=True,
    )
    assert incident.status_code == 200
    assert any(call[0] == other_id and call[1] == "email_incident" for call in calls)


def test_api_assignment_and_incident_creation_are_wired(
    app, client, api_token, user_a, monkeypatch
):
    calls: list[tuple] = []
    monkeypatch.setattr(api, "send_pref_email", lambda *args: calls.append(args) or True)
    other_id = _recipient(app, user_a["workspace_id"], "api-assignee@example.com")
    headers = {"Authorization": f"Bearer {api_token}"}
    project = client.post(
        "/api/v1/workspaces/1/projects", json={"name": "API email project"}, headers=headers
    )
    assert project.status_code == 201
    project_id = project.get_json()["data"]["id"]
    task = client.post(
        "/api/v1/workspaces/1/tasks",
        json={"title": "API email task", "project_id": project_id, "assignee_id": other_id},
        headers=headers,
    )
    assert task.status_code == 201
    assert any(call[0] == other_id and call[1] == "email_task" for call in calls)

    incident = client.post(
        "/api/v1/workspaces/1/incidents",
        json={"title": "API email incident", "owner_id": other_id},
        headers=headers,
    )
    assert incident.status_code == 201
    assert any(call[0] == other_id and call[1] == "email_incident" for call in calls)


def test_docs_require_platform_admin_or_admin_token(app, client, api_token):
    assert client.get("/api/v1/docs").status_code == 403
    assert client.get("/api/v1/openapi.json").status_code == 403

    # A normal (non-admin) token is not enough.
    headers = {"Authorization": f"Bearer {api_token}"}
    assert client.get("/api/v1/docs", headers=headers).status_code == 403
    assert client.get("/api/v1/openapi.json", headers=headers).status_code == 403

    with app.app_context():
        admin = User(
            email="admin@example.com",
            name="Admin",
            password_hash=hash_password("StrongPass123!"),
            role="admin",
        )
        db.session.add(admin)
        db.session.commit()
        plain = "admin-token-value"
        db.session.add(ApiToken(user_id=admin.id, name="admin", token_hash=hash_api_token(plain)))
        db.session.commit()

    admin_headers = {"Authorization": "Bearer admin-token-value"}
    docs = client.get("/api/v1/docs", headers=admin_headers)
    assert docs.status_code == 200
    assert b"swagger-ui-bundle.js" in docs.data
    assert "script-src 'self'" in docs.headers["Content-Security-Policy"]
    spec = client.get("/api/v1/openapi.json", headers=admin_headers)
    assert spec.status_code == 200
    assert spec.get_json()["openapi"] == "3.0.3"
    assert "/api/v1/webhooks/github" in spec.get_json()["paths"]


def test_swagger_assets_are_served_locally(client):
    for asset in (
        "/static/swagger/swagger-ui.css",
        "/static/swagger/swagger-ui-bundle.js",
        "/static/swagger/swagger-ui-standalone-preset.js",
        "/static/swagger/docs-init.js",
    ):
        response = client.get(asset)
        assert response.status_code == 200
        assert len(response.data) > 0
