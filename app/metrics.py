"""Prometheus-compatible application metrics.

Metrics are exposed at ``GET /metrics`` in the Prometheus text exposition
format. Default process and Python-GC metrics from ``prometheus_client`` are
included automatically.
"""

from __future__ import annotations

import time

from flask import Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

REQUESTS = Counter(
    "cloudtaskops_http_requests_total",
    "Total number of HTTP requests handled by CloudTaskOps.",
    ["method", "endpoint", "status"],
)
LATENCY = Histogram(
    "cloudtaskops_http_request_duration_seconds",
    "HTTP request duration in seconds.",
    ["method", "endpoint"],
)
ERRORS = Counter(
    "cloudtaskops_http_errors_total",
    "Total number of HTTP responses with a 4xx or 5xx status.",
    ["method", "endpoint", "status"],
)
UPTIME = Gauge(
    "cloudtaskops_uptime_seconds",
    "Seconds since the application process started.",
)

_STARTED_AT = time.monotonic()


def observe_request(method: str, endpoint: str, status: int, duration: float) -> None:
    """Record one completed HTTP request."""
    REQUESTS.labels(method=method, endpoint=endpoint, status=str(status)).inc()
    LATENCY.labels(method=method, endpoint=endpoint).observe(duration)
    if status >= 400:
        ERRORS.labels(method=method, endpoint=endpoint, status=str(status)).inc()


def metrics_response() -> Response:
    """Build the Prometheus exposition response with a live uptime value."""
    UPTIME.set(time.monotonic() - _STARTED_AT)
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
