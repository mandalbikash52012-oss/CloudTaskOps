"""Security control tests: headers, CSRF, API keys and request limits."""

from __future__ import annotations

from app import create_app


def test_secure_headers_are_present(client):
    response = client.get("/")
    headers = response.headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert "geolocation=()" in headers["Permissions-Policy"]


def test_api_key_is_required_when_configured(secured_client):
    assert secured_client.get("/api/tasks").status_code == 403
    response = secured_client.get("/api/tasks", headers={"X-API-Key": "test-api-key-123"})
    assert response.status_code == 200
    assert response.get_json()["success"] is True


def test_wrong_api_key_is_rejected(secured_client):
    response = secured_client.get("/api/tasks", headers={"X-API-Key": "wrong"})
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "forbidden"


def test_health_endpoints_stay_public(secured_client):
    assert secured_client.get("/health").status_code == 200
    assert secured_client.get("/ready").status_code == 200
    assert secured_client.get("/metrics").status_code == 200


def test_request_body_size_is_limited(client):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Too large",
            "description": "A" * (1024 * 1024 + 100),
        },
    )
    assert response.status_code == 413


def test_api_key_clients_are_exempt_from_csrf(secured_client):
    response = secured_client.post(
        "/api/tasks",
        json={"title": "API key client"},
        headers={"X-API-Key": "test-api-key-123"},
    )
    assert response.status_code == 201


def test_demo_mode_blocks_all_api_mutations(demo_client):
    for method, path, kwargs in (
        ("post", "/api/tasks", {"json": {"title": "Not allowed"}}),
        ("put", "/api/tasks/1", {"json": {"title": "Not allowed"}}),
        ("delete", "/api/tasks/1", {}),
    ):
        response = getattr(demo_client, method)(path, **kwargs)
        assert response.status_code == 403
        body = response.get_json()
        assert body["success"] is False
        assert body["error"]["code"] == "forbidden"
        assert "read-only" in body["error"]["message"].lower()


def test_demo_mode_blocks_all_web_mutations(demo_client):
    for path in (
        "/tasks",
        "/tasks/1/update",
        "/tasks/1/complete",
        "/tasks/1/delete",
    ):
        response = demo_client.post(path, data={"title": "Not allowed"})
        assert response.status_code == 403
        assert b"read-only" in response.data.lower()


def test_demo_mode_keeps_read_endpoints_working(demo_client):
    for path in ("/", "/tasks", "/api/tasks", "/api/stats", "/api/tasks/1", "/health"):
        assert demo_client.get(path).status_code == 200


def test_demo_mode_hides_mutation_controls(demo_client):
    html = demo_client.get("/").data.decode()
    assert "Read-only demonstration" in html
    assert "READ-ONLY DEMO" in html
    assert "New task" not in html
    assert 'data-action="delete"' not in html
    assert "Read-only</span>" in html


def test_session_cookie_flags_are_explicit(secured_client):
    """Local HTTP sessions are HttpOnly and SameSite=Lax but not Secure."""
    response = secured_client.get("/")
    cookie = response.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie


def test_session_cookie_is_secure_behind_https_proxy(secured_client):
    """ProxyFix lets the app detect Render's HTTPS proxy and set Secure."""
    response = secured_client.get(
        "/",
        base_url="https://cloudtaskops.test",
        headers={"X-Forwarded-Proto": "https"},
    )
    assert "Secure" in response.headers.get("Set-Cookie", "")


def test_demo_mode_blocks_even_with_valid_api_key(db_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": db_path,
            "DEMO_MODE": True,
            "CSRF_ENABLED": False,
            "API_KEY": "valid-key",
            "SECRET_KEY": "test-only-secret-key",
        }
    )
    response = app.test_client().post(
        "/api/tasks",
        json={"title": "Still blocked"},
        headers={"X-API-Key": "valid-key"},
    )
    assert response.status_code == 403
    assert "read-only" in response.get_json()["error"]["message"].lower()
