"""SSRF protections and job-driven incident automation."""

from __future__ import annotations

import subprocess
from datetime import timedelta

import pytest

from platform_app import monitoring
from platform_app.extensions import db
from platform_app.jobs import enqueue, process_once
from platform_app.models import CheckResult, Incident, Job, Service, utcnow


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "file:///etc/passwd",
        "ftp://example.com/",
        "http://user:pass@example.com/",
    ],
)
def test_unsafe_targets_are_rejected(url):
    with pytest.raises(monitoring.UnsafeTargetError):
        monitoring.validate_target(url)


def test_public_target_is_pinned(monkeypatch):
    monkeypatch.setattr(
        monitoring.socket,
        "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("93.184.215.14", 80))],
    )
    url, port, host, scheme, pinned = monitoring.validate_target("https://example.com/health")
    assert (port, host, scheme, pinned) == (443, "example.com", "https", "93.184.215.14")


def test_check_url_disables_redirects_and_pins_dns(monkeypatch):
    monkeypatch.setattr(
        monitoring.socket,
        "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("93.184.215.14", 443))],
    )
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        return subprocess.CompletedProcess(command, 0, stdout="200 0.125\n", stderr="")

    monkeypatch.setattr(monitoring.subprocess, "run", fake_run)
    result = monitoring.check_url("https://example.com/health", timeout=4)
    assert result == {"ok": True, "status_code": 200, "response_ms": 125, "error": None}
    assert "--no-location" in captured["command"]
    assert "example.com:443:93.184.215.14" in captured["command"]
    assert "--max-time" in captured["command"]


def test_three_failures_open_incident_and_recovery_resolves(app, user_a, monkeypatch):
    with app.app_context():
        db.session.add(
            Service(
                workspace_id=user_a["workspace_id"],
                name="Checkout API",
                url="https://example.com/health",
                interval_seconds=60,
            )
        )
        db.session.commit()
        service_id = Service.query.first().id

    monkeypatch.setattr(
        "platform_app.jobs.check_url",
        lambda url: {"ok": False, "status_code": 503, "response_ms": 50, "error": "HTTP 503"},
    )
    with app.app_context():
        service = db.session.get(Service, service_id)
        service.last_checked_at = utcnow()
        db.session.commit()
        for index in range(4):
            enqueue(
                "service_check",
                {"service_id": service_id},
                f"manual-check:{service_id}:{index}",
                user_a["workspace_id"],
            )

    process_once(app)

    with app.app_context():
        service = db.session.get(Service, service_id)
        assert service.consecutive_failures == 4
        incident = Incident.query.filter_by(service_id=service_id).first()
        assert incident is not None
        assert incident.status == "open"
        incident_id = incident.id

    monkeypatch.setattr(
        "platform_app.jobs.check_url",
        lambda url: {"ok": True, "status_code": 200, "response_ms": 30, "error": None},
    )
    with app.app_context():
        enqueue(
            "service_check",
            {"service_id": service_id},
            f"manual-check:{service_id}:recovery",
            user_a["workspace_id"],
        )
    process_once(app)

    with app.app_context():
        incident = db.session.get(Incident, incident_id)
        assert incident.status == "resolved"
        assert "recovered" in incident.resolution_notes.lower()
        assert CheckResult.query.filter_by(service_id=service_id).count() == 5


def test_job_dedupe_and_failure_tracking(app, user_a):
    with app.app_context():
        assert enqueue("unknown_kind", {}, "unknown:1", user_a["workspace_id"]) is True
        assert enqueue("unknown_kind", {}, "unknown:1", user_a["workspace_id"]) is False

    process_once(app)
    with app.app_context():
        job = Job.query.filter_by(dedupe_key="unknown:1").first()
        assert job.attempts == 1
        assert job.status == "queued"
        assert "Unknown job kind" in job.error

    # Force the retry window to elapse and exhaust attempts.
    with app.app_context():
        job = Job.query.filter_by(dedupe_key="unknown:1").first()
        job.run_at = utcnow() - timedelta(minutes=1)
        job.attempts = 2
        db.session.commit()
    process_once(app)
    with app.app_context():
        job = Job.query.filter_by(dedupe_key="unknown:1").first()
        assert job.attempts == 3
        assert job.status == "failed"
