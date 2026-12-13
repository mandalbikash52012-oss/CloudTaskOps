"""Prometheus metric families, scrape endpoint and JSON log formatting."""

from __future__ import annotations

import json
import logging
from datetime import timedelta

from platform_app.extensions import db
from platform_app.jobs import enqueue, process_once
from platform_app.logging_config import JSONFormatter
from platform_app.metrics import get_metrics
from platform_app.models import Job, Service, utcnow


def _counter_value(counter, **labels) -> float:
    return counter.labels(**labels)._value.get()


def test_metrics_endpoint_exposes_internal_metrics_and_health_still_works(client, app):
    with app.app_context():
        metrics = get_metrics()
    assert metrics is not None

    health = client.get("/platform/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "healthy"

    response = client.get("/platform/metrics")
    assert response.status_code == 200
    body = response.data.decode()
    assert "text/plain" in response.content_type
    for family in (
        "platform_http_requests_total",
        "platform_http_request_duration_seconds_bucket",
        "platform_http_errors_total",
        "platform_uptime_seconds",
        "platform_job_failures_total",
        "platform_service_checks_total",
    ):
        assert family in body
    assert "platform_uptime_seconds " in body


def test_request_and_error_counters_are_recorded(client, app):
    with app.app_context():
        metrics = get_metrics()
    assert metrics is not None

    client.get("/login")
    value = _counter_value(
        metrics.http_requests, method="GET", endpoint="platform.login", status="200"
    )
    assert value == 1.0
    assert metrics.http_duration.labels(method="GET", endpoint="platform.login")._sum.get() > 0

    client.get("/api/v1/workspaces")  # anonymous -> 401
    assert (
        _counter_value(
            metrics.http_errors,
            method="GET",
            endpoint="platform_api.list_workspaces",
            status="401",
        )
        == 1.0
    )


def test_scrape_endpoint_is_excluded_from_request_counters(client, app):
    with app.app_context():
        metrics = get_metrics()
    assert metrics is not None
    for _ in range(3):
        assert client.get("/platform/metrics").status_code == 200
    assert (
        _counter_value(
            metrics.http_requests,
            method="GET",
            endpoint="platform.platform_metrics",
            status="200",
        )
        == 0.0
    )


def test_job_failure_metric_increments_when_job_exhausts_retries(app, user_a):
    with app.app_context():
        enqueue("broken_kind", {}, "metrics:broken:1", user_a["workspace_id"])
    process_once(app)
    with app.app_context():
        job = Job.query.filter_by(dedupe_key="metrics:broken:1").one()
        job.run_at = utcnow() - timedelta(minutes=1)
        job.attempts = job.max_attempts - 1
        db.session.commit()
    process_once(app)

    with app.app_context():
        metrics = get_metrics()
    assert metrics is not None
    assert _counter_value(metrics.job_failures, kind="broken_kind") == 1.0


def test_service_check_metric_records_result(app, user_a, monkeypatch):
    monkeypatch.setattr(
        "platform_app.jobs.check_url",
        lambda url: {"ok": False, "status_code": 503, "response_ms": 12, "error": "HTTP 503"},
    )
    with app.app_context():
        db.session.add(
            Service(
                workspace_id=user_a["workspace_id"],
                name="Metrics service",
                url="https://example.com/health",
            )
        )
        db.session.commit()
        service_id = Service.query.one().id
        service = db.session.get(Service, service_id)
        service.last_checked_at = utcnow()
        enqueue(
            "service_check",
            {"service_id": service_id},
            "metrics:check:1",
            user_a["workspace_id"],
        )
        db.session.commit()
    process_once(app)

    with app.app_context():
        metrics = get_metrics()
    assert metrics is not None
    assert _counter_value(metrics.service_checks, result="error") == 1.0


def test_json_formatter_is_single_line_and_drops_secrets(app):
    assert any(isinstance(handler.formatter, JSONFormatter) for handler in app.logger.handlers)

    record = app.logger.makeRecord(
        name="platform_app",
        level=logging.INFO,
        fn=__file__,
        lno=1,
        msg="structured_event with a newline\nsecond line",
        args=(),
        exc_info=None,
    )
    record.password = "super-secret-value"  # type: ignore[attr-defined]
    record.event = "scrubbed"
    rendered = JSONFormatter().format(record)
    assert "\n" not in rendered
    parsed = json.loads(rendered)
    assert parsed["message"].startswith("structured_event")
    assert parsed["event"] == "scrubbed"
    assert "password" not in parsed
    assert "super-secret-value" not in rendered


def test_noop_email_log_is_structured_json(app, monkeypatch):
    from io import StringIO

    from platform_app import notifications

    def forbidden_smtp(*_args, **_kwargs):
        raise AssertionError("SMTP must not be contacted without SMTP_HOST")

    monkeypatch.setattr(notifications.smtplib, "SMTP", forbidden_smtp)
    handler = next(
        handler for handler in app.logger.handlers if isinstance(handler.formatter, JSONFormatter)
    )
    stream = StringIO()
    handler.setStream(stream)
    handler.setLevel(logging.WARNING)
    app.logger.setLevel(logging.WARNING)
    with app.app_context():
        assert notifications.send_email("subject", "body", "someone@example.com") is False
    lines = [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
    skipped = [line for line in lines if line.get("message") == "email_skipped"]
    assert skipped and skipped[-1]["reason"] == "SMTP_HOST is not configured"
