"""Authenticated CloudTaskOps platform application factory."""

from __future__ import annotations

import time
from typing import Any

from flask import Flask, g, jsonify, render_template, request
from flask_login import current_user, login_user
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import load_config, to_flask_config
from .extensions import db, login_manager, migrate
from .logging_config import configure_logging
from .metrics import METRICS_PATH, get_metrics, init_metrics, metrics_response

__version__ = "2.0.0"


def create_platform_app(overrides: dict[str, Any] | None = None) -> Flask:
    """Create the authenticated platform application."""
    config = load_config(overrides)
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.update(to_flask_config(config))
    app.config["SQLALCHEMY_DATABASE_URI"] = config.DATABASE_URL
    app.config["PROPAGATE_EXCEPTIONS"] = False
    # Trust the single reverse proxy in front of Render/ingress so HTTPS and
    # client IP detection work correctly for secure cookies and audit logs.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    configure_logging(app)
    init_metrics(app)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    from .models import User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    from .api import api_bp
    from .api_v2 import api_v2_bp
    from .web import web_bp

    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(api_v2_bp)

    @app.before_request
    def _public_demo_guard():
        """Make the public showcase strictly read-only and self-contained."""
        if not app.config["PUBLIC_DEMO"]:
            return None
        blocked_endpoints = {
            "platform.admin",
            "platform.register",
            "platform.automation_run",
            "platform_api.api_docs",
            "platform_api.github_webhook",
            "platform_api.openapi_json",
        }
        read_only_analysis = (
            request.method == "POST" and request.endpoint == "platform_api_v2.incident_triage"
        )
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not read_only_analysis:
            return jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "read_only",
                        "message": (
                            "Public demonstration is read-only. "
                            "Local installation is required for changes."
                        ),
                    },
                }
            ), 403
        if request.endpoint in blocked_endpoints:
            return jsonify(
                {
                    "success": False,
                    "error": {"code": "forbidden", "message": "Not available in public demo mode."},
                }
            ), 403
        # Give anonymous visitors a viewer session automatically so the
        # dashboard is readable without registration.
        if not current_user.is_authenticated and request.endpoint not in {
            "platform.static",
            "platform.login",
        }:
            demo_user = User.query.filter_by(email=config.PUBLIC_DEMO_EMAIL).first()
            if demo_user is not None:
                login_user(demo_user)
        return None

    @app.errorhandler(HTTPException)
    def handle_http(exc: HTTPException):
        if request.path.startswith("/api/"):
            return jsonify(
                {
                    "success": False,
                    "error": {
                        "code": exc.name.lower().replace(" ", "_"),
                        "message": exc.description,
                    },
                }
            ), exc.code or 500
        return render_template("platform_error.html", error=exc), exc.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        app.logger.exception("unhandled_platform_error", exc_info=exc)
        if request.path.startswith("/api/"):
            return jsonify(
                {
                    "success": False,
                    "error": {"code": "internal_error", "message": "An unexpected error occurred."},
                }
            ), 500
        return render_template("platform_error.html", error=None), 500

    @app.before_request
    def _metrics_start() -> None:
        g.platform_metrics_start = time.perf_counter()

    @app.after_request
    def _record_metrics(response):
        metrics = get_metrics()
        started = getattr(g, "platform_metrics_start", None)
        # The scrape endpoint must not count itself (it would distort rates).
        if metrics is not None and started is not None and request.path != METRICS_PATH:
            metrics.observe_request(
                request.method,
                request.endpoint or "unknown",
                response.status_code,
                time.perf_counter() - started,
            )
        return response

    @app.after_request
    def _secure_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.get("/platform/health")
    def platform_health():
        try:
            db.session.execute(db.text("SELECT 1"))
            return jsonify({"status": "healthy", "database": "ok", "version": __version__}), 200
        except Exception:
            return jsonify({"status": "unhealthy", "database": "unavailable"}), 503

    @app.get("/platform/ready")
    def platform_ready():
        """Readiness probe: can this instance serve requests right now?"""
        try:
            db.session.execute(db.text("SELECT 1"))
            return jsonify({"status": "ready", "database": "ok", "version": __version__}), 200
        except Exception:
            return jsonify({"status": "not_ready", "database": "unavailable"}), 503

    @app.get(METRICS_PATH)
    def platform_metrics():
        """Internal Prometheus scrape endpoint (no auth; bind to loopback)."""
        return metrics_response()

    return app
