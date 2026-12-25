"""Tests for optional Gemini incident triage and deterministic fallback."""

from __future__ import annotations

import json
import urllib.error

import pytest

from platform_app import create_platform_app
from platform_app.ai_triage import FALLBACK_LABEL, analyze_incident
from platform_app.api import RATE_LIMIT
from platform_app.extensions import db
from platform_app.models import ApiToken, AuditLog, Incident
from platform_app.security import hash_api_token
from platform_cli import seed_public_demo


class FakeResponse:
    """Minimal file-like response for urllib.request.urlopen."""

    def __init__(self, payload: object) -> None:
        self._body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


def _seed_incident(app, workspace_id: int, user_id: int) -> int:
    with app.app_context():
        incident = Incident(
            workspace_id=workspace_id,
            title="Checkout API returning 500",
            description="Elevated error rate after the latest deployment.",
            severity="SEV2",
            status="open",
            created_by=user_id,
        )
        db.session.add(incident)
        db.session.commit()
        return int(incident.id)


def test_fallback_structure_and_severity(app):
    with app.app_context():
        app.config["GEMINI_API_KEY"] = None
        result = analyze_incident("Database outage", "Primary replica is down.", "SEV1")
        dotted = analyze_incident("API v1.2 returning 500.", "", None)
    assert len(dotted["summary"].split(". ")) == 2
    assert set(result) >= {"summary", "suggested_severity", "troubleshooting_steps", "source"}
    assert result["source"] == "fallback"
    assert result["label"] == FALLBACK_LABEL
    assert result["suggested_severity"] == "critical"
    assert len(result["summary"].split(". ")) == 2
    assert len(result["troubleshooting_steps"]) == 3
    assert all(isinstance(step, str) and step for step in result["troubleshooting_steps"])


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Production outage and data loss", "critical"),
        ("API returning 500 timeout", "high"),
        ("Intermittent slow response", "medium"),
        ("Documentation typo in runbook", "low"),
    ],
)
def test_heuristic_severity_classification(app, title, expected):
    with app.app_context():
        app.config["GEMINI_API_KEY"] = None
        result = analyze_incident(title, "")
    assert result["suggested_severity"] == expected


def test_gemini_success_path(app, monkeypatch):
    captured: dict = {}
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {
                                    "summary": (
                                        "Checkout errors began after a recent release. "
                                        "Roll back or inspect the failing deployment first."
                                    ),
                                    "suggested_severity": "high",
                                    "troubleshooting_steps": [
                                        "Inspect the last deployment diff.",
                                        "Check API error logs and health probes.",
                                        "Notify the owning team and confirm recovery.",
                                    ],
                                }
                            )
                        }
                    ]
                }
            }
        ]
    }

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["headers"] = request.headers
        captured["timeout"] = timeout
        return FakeResponse(payload)

    monkeypatch.setattr("platform_app.ai_triage.urllib.request.urlopen", fake_urlopen)
    with app.app_context():
        app.config["GEMINI_API_KEY"] = "test-key-not-real"
        app.config["GEMINI_MODEL"] = "gemini-2.5-flash"
        result = analyze_incident("Checkout 500", "Errors after deploy", "SEV2")

    assert result["source"] == "gemini"
    assert result["suggested_severity"] == "high"
    assert len(result["troubleshooting_steps"]) == 3
    assert captured["timeout"] == 10
    assert "test-key-not-real" not in captured["url"]
    assert (
        captured["headers"].get("X-goog-api-key") or captured["headers"].get("x-goog-api-key")
    ) == "test-key-not-real"


@pytest.mark.parametrize(
    "failure",
    [TimeoutError("timed out"), urllib.error.URLError("network down"), b'{"bad": "json"}'],
)
def test_gemini_error_gracefully_falls_back(app, monkeypatch, failure):
    def fake_urlopen(_request, timeout=None):
        if isinstance(failure, Exception):
            raise failure
        return FakeResponse(failure)

    monkeypatch.setattr("platform_app.ai_triage.urllib.request.urlopen", fake_urlopen)
    with app.app_context():
        app.config["GEMINI_API_KEY"] = "test-key-not-real"
        result = analyze_incident("API latency", "Slow responses", "SEV3")
    assert result["source"] == "fallback"
    assert result["label"] == FALLBACK_LABEL
    assert len(result["troubleshooting_steps"]) == 3


def test_triage_endpoint_shape_and_no_db_mutation(app, client, user_a, api_token):
    incident_id = _seed_incident(app, user_a["workspace_id"], user_a["id"])
    with app.app_context():
        before_logs = AuditLog.query.count()
        before_incidents = Incident.query.count()

    headers = {"Authorization": f"Bearer {api_token}"}
    response = client.post(f"/api/v2/incidents/{incident_id}/triage", headers=headers)
    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["incident_id"] == incident_id
    assert body["data"]["source"] == "fallback"
    assert body["data"]["suggested_severity"] == "high"
    assert len(body["data"]["troubleshooting_steps"]) == 3

    with app.app_context():
        assert AuditLog.query.count() == before_logs
        assert Incident.query.count() == before_incidents


def test_triage_endpoint_requires_auth(app, client, user_a):
    incident_id = _seed_incident(app, user_a["workspace_id"], user_a["id"])
    response = client.post(f"/api/v2/incidents/{incident_id}/triage")
    assert response.status_code == 401


def _demo_client(db_url):
    demo = create_platform_app(
        {
            "TESTING": True,
            "DATABASE_URL": db_url,
            "PUBLIC_DEMO": True,
            "REGISTRATION_ENABLED": False,
            "SESSION_COOKIE_SECURE": False,
            "LOG_LEVEL": "ERROR",
            # Even a configured key must stay unused in public demo mode.
            "GEMINI_API_KEY": "demo-key-must-not-be-used",
        }
    )
    import platform_cli

    platform_cli.app = demo
    seed_public_demo()
    return demo, demo.test_client()


def test_public_demo_triage_is_read_only(db_url, monkeypatch):
    def forbidden_urlopen(_request, timeout=None):
        raise AssertionError("network must not be called in public demo mode")

    monkeypatch.setattr("platform_app.ai_triage.urllib.request.urlopen", forbidden_urlopen)
    demo, client = _demo_client(db_url)
    with demo.app_context():
        before_logs = AuditLog.query.count()
        before_incidents = Incident.query.count()

    response = client.post("/api/v2/incidents/1/triage", json={})
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["source"] == "fallback"
    assert data["label"] == FALLBACK_LABEL
    assert len(data["troubleshooting_steps"]) == 3

    with demo.app_context():
        assert AuditLog.query.count() == before_logs
        assert Incident.query.count() == before_incidents


def test_public_demo_triage_rate_limit(db_url):
    _demo, client = _demo_client(db_url)
    environ = {"REMOTE_ADDR": "198.51.100.23"}
    for _ in range(RATE_LIMIT):
        response = client.post("/api/v2/incidents/1/triage", json={}, environ_base=environ)
        assert response.status_code == 200
    response = client.post("/api/v2/incidents/1/triage", json={}, environ_base=environ)
    assert response.status_code == 429


def test_workspace_isolation_v2(app, client, user_a, user_b):
    incident_id = _seed_incident(app, user_a["workspace_id"], user_a["id"])
    with app.app_context():
        other_token = "other-workspace-token"
        db.session.add(
            ApiToken(user_id=user_b["id"], name="other", token_hash=hash_api_token(other_token))
        )
        db.session.commit()
    response = client.post(
        f"/api/v2/incidents/{incident_id}/triage",
        headers={"Authorization": "Bearer other-workspace-token"},
    )
    assert response.status_code == 403
