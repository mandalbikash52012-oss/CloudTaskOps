"""Application startup, health, readiness, metrics and error-handling tests."""

from __future__ import annotations


def test_app_factory_creates_configured_app(app):
    assert app.config["TESTING"] is True
    assert app.config["SECRET_KEY"] == "test-only-secret-key"
    assert "web" in app.blueprints
    assert "api" in app.blueprints
    assert "system" in app.blueprints


def test_dashboard_returns_200_with_branding(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.data.decode()
    assert "CloudTaskOps" in body
    assert "Progress tracking" in body
    assert "Total tasks" in body


def test_tasks_page_returns_200(client):
    response = client.get("/tasks")
    assert response.status_code == 200
    assert b"Task management" in response.data


def test_health_endpoint_reports_database_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "healthy"
    assert body["checks"]["database"] == "ok"
    assert "timestamp" in body


def test_ready_endpoint_reports_ready(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ready"


def test_metrics_endpoint_exposes_prometheus_text(client):
    client.get("/")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.content_type.startswith("text/plain")
    body = response.data.decode()
    assert "cloudtaskops_http_requests_total" in body
    assert "cloudtaskops_uptime_seconds" in body
    assert "python_gc_objects_collected_total" in body


def test_favicon_request_is_silent(client):
    assert client.get("/favicon.ico").status_code == 204


def test_web_404_returns_friendly_html(client):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    body = response.data.decode()
    assert "404" in body
    assert "Back to dashboard" in body


def test_api_404_returns_structured_json(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    body = response.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "not_found"


def test_api_405_returns_structured_json(client):
    response = client.post("/api/stats")
    assert response.status_code == 405
    body = response.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "method_not_allowed"


def test_unexpected_exception_is_handled(app, client):
    def boom():
        raise RuntimeError("deliberate test failure")

    app.add_url_rule("/boom", "boom", boom)
    response = client.get("/boom")
    assert response.status_code == 500
    assert b"unexpected error" in response.data
