"""Platform-specific Prometheus metrics.

Each application instance owns an isolated ``CollectorRegistry`` so tests and
multiple app instances never share or double-register metric families. The
registry is attached to ``app.extensions['platform_metrics']`` by
:func:`init_metrics`; request instrumentation lives in ``platform_app.__init__``.

The ``/platform/metrics`` endpoint is intentionally unauthenticated so that
Prometheus can scrape it. It is an *internal* endpoint: bind it to loopback /
a private network and never expose it publicly. Only route names (never query
strings, form values, headers or request bodies) are used as label values.
"""

from __future__ import annotations

import time
from typing import Any

from flask import Flask, Response, current_app, has_app_context
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

EXTENSION_KEY = "platform_metrics"
METRICS_PATH = "/platform/metrics"


class PlatformMetrics:
    """Collection of platform metric families on a private registry."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.started_at = time.monotonic()

        self.http_requests = Counter(
            "platform_http_requests_total",
            "Total HTTP requests processed by the platform.",
            ["method", "endpoint", "status"],
            registry=self.registry,
        )
        self.http_duration = Histogram(
            "platform_http_request_duration_seconds",
            "HTTP request latency in seconds.",
            ["method", "endpoint"],
            registry=self.registry,
        )
        self.http_errors = Counter(
            "platform_http_errors_total",
            "Total HTTP responses with a 4xx or 5xx status.",
            ["method", "endpoint", "status"],
            registry=self.registry,
        )
        self.uptime = Gauge(
            "platform_uptime_seconds",
            "Seconds since this application process started.",
            registry=self.registry,
        )
        self.job_failures = Counter(
            "platform_job_failures_total",
            "Background jobs that exhausted their retry budget.",
            ["kind"],
            registry=self.registry,
        )
        self.service_checks = Counter(
            "platform_service_checks_total",
            "Service health check results.",
            ["result"],
            registry=self.registry,
        )

    def observe_request(self, method: str, endpoint: str, status: int, duration: float) -> None:
        """Record one completed request (never called for the scrape endpoint)."""
        status_label = str(status)
        self.http_requests.labels(method=method, endpoint=endpoint, status=status_label).inc()
        self.http_duration.labels(method=method, endpoint=endpoint).observe(duration)
        if status >= 400:
            self.http_errors.labels(method=method, endpoint=endpoint, status=status_label).inc()

    def record_job_failure(self, kind: str) -> None:
        self.job_failures.labels(kind=kind).inc()

    def record_service_check(self, ok: bool) -> None:
        self.service_checks.labels(result="ok" if ok else "error").inc()

    def render(self) -> tuple[bytes, str]:
        """Return the latest metrics in the Prometheus text exposition format."""
        self.uptime.set(time.monotonic() - self.started_at)
        return generate_latest(self.registry), CONTENT_TYPE_LATEST


def init_metrics(app: Flask) -> PlatformMetrics:
    """Create and attach an isolated metric registry to ``app``."""
    metrics = PlatformMetrics()
    app.extensions[EXTENSION_KEY] = metrics
    return metrics


def get_metrics() -> PlatformMetrics | None:
    """Return the current app's metrics, or None outside an app context."""
    if not has_app_context():
        return None
    metrics: Any = current_app.extensions.get(EXTENSION_KEY)
    return metrics if isinstance(metrics, PlatformMetrics) else None


def metrics_response() -> Response:
    """Build the unauthenticated, internal-only Prometheus scrape response."""
    metrics = get_metrics()
    if metrics is None:  # pragma: no cover - only when called without an app
        return Response("# platform metrics unavailable\n", status=503, mimetype="text/plain")
    body, content_type = metrics.render()
    return Response(body, status=200, content_type=content_type)
