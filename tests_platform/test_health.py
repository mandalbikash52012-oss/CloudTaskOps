"""Application health and readiness endpoints for v2."""

from __future__ import annotations


def test_health_endpoint_reports_database_ok(client):
    response = client.get("/platform/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "healthy"
    assert body["database"] == "ok"
    assert "version" in body


def test_ready_endpoint_reports_ready(client):
    response = client.get("/platform/ready")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ready"
    assert body["database"] == "ok"


def test_metrics_endpoint_exposes_platform_metrics(client):
    response = client.get("/platform/metrics")
    assert response.status_code == 200
    assert "platform_http_requests_total" in response.data.decode()
