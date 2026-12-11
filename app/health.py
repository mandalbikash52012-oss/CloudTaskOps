"""Liveness, readiness and metrics endpoints."""

from __future__ import annotations

import sqlite3

from flask import Blueprint, Response, current_app, jsonify

from .db.database import get_db, utc_now
from .metrics import metrics_response

system_bp = Blueprint("system", __name__)


def _database_ok() -> bool:
    """Check that the database connection can execute a simple query."""
    try:
        get_db().execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False


@system_bp.get("/health")
def health() -> tuple[Response, int]:
    """Liveness probe: is the application alive and its database reachable?"""
    database_ok = _database_ok()
    status_code = 200 if database_ok else 503
    body = {
        "status": "healthy" if database_ok else "unhealthy",
        "checks": {"database": "ok" if database_ok else "unavailable"},
        "timestamp": utc_now(),
    }
    if not database_ok:
        current_app.logger.error("health_check_failed", extra={"check": "database"})
    return jsonify(body), status_code


@system_bp.get("/ready")
def ready() -> tuple[Response, int]:
    """Readiness probe: is the application ready to accept traffic?"""
    database_ok = _database_ok()
    body = {
        "status": "ready" if database_ok else "not_ready",
        "database": "ok" if database_ok else "unavailable",
        "timestamp": utc_now(),
    }
    return jsonify(body), 200 if database_ok else 503


@system_bp.get("/metrics")
def metrics() -> Response:
    """Expose Prometheus-format application and process metrics."""
    return metrics_response()
