"""Security header and session-cookie assertions for the platform."""

from __future__ import annotations


def test_secure_headers_on_web_and_api(client):
    response = client.get("/login")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert "geolocation=()" in response.headers["Permissions-Policy"]

    api = client.get("/api/v1/status")
    assert api.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in api.headers["Content-Security-Policy"]


def test_session_cookie_is_hardened(app, client):
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    response = client.get("/login")
    assert "HttpOnly" in response.headers.get("Set-Cookie", "")
