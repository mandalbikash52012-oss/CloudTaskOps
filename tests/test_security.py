"""Security control tests: headers, CSRF, API keys and request limits."""

from __future__ import annotations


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
