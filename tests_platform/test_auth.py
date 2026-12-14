"""Authentication, session and rate-limit behaviour."""

from __future__ import annotations

import re

from tests_platform.conftest import csrf, login, register


def test_registration_creates_user_workspace_and_owner_membership(app, client):
    register(client, "New User", "new@example.com")
    with app.app_context():
        from platform_app.models import Membership, User, Workspace

        user = User.query.filter_by(email="new@example.com").first()
        assert user is not None
        assert user.password_hash.startswith("scrypt:")
        assert Workspace.query.filter_by(owner_id=user.id).count() == 1
        membership = Membership.query.filter_by(user_id=user.id).first()
        assert membership.role == "owner"


def test_login_success_and_logout(client):
    register(client, "Login User", "login@example.com")
    response = login(client, "login@example.com")
    assert response.status_code == 200
    assert client.get("/").status_code == 200
    response = client.post("/logout", data={"csrf_token": csrf(client)}, follow_redirects=True)
    assert response.status_code == 200
    assert client.get("/").status_code == 302


def test_wrong_password_does_not_authenticate(client):
    register(client, "Wrong Pass", "wrong@example.com")
    response = login(client, "wrong@example.com", "not-the-password")
    assert response.status_code == 200
    assert client.get("/").status_code == 302


def test_login_lockout_after_repeated_failures(client):
    register(client, "Locked User", "locked@example.com")
    for _ in range(6):
        login(client, "locked@example.com", "bad-password")
    assert b"Too many failed attempts" in login(client, "locked@example.com").data


def test_csrf_missing_is_rejected(client):
    response = client.post("/login", data={"email": "x@example.com", "password": "y"})
    assert response.status_code == 403
    assert b"CSRF" in response.data


def test_registration_can_be_disabled(app, client):
    app.config["REGISTRATION_ENABLED"] = False
    assert client.get("/register").status_code == 403
    response = client.post(
        "/register",
        data={
            "csrf_token": re.search(
                r'name="csrf_token" value="([^"]+)"', client.get("/login").data.decode()
            ).group(1),
            "name": "No",
            "email": "no@example.com",
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 403


def test_duplicate_registration_is_rejected(app, client):
    register(client, "Dup User", "dup@example.com")
    register(client, "Dup User", "dup@example.com")
    with app.app_context():
        from platform_app.models import User

        assert User.query.filter_by(email="dup@example.com").count() == 1
