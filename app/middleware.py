"""Request middleware: timing, metrics, security headers and access control."""

from __future__ import annotations

import secrets
import time

from flask import Flask, current_app, g, request, session

from .errors import ForbiddenError
from .metrics import observe_request

SECURE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    ),
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def get_csrf_token() -> str:
    """Return the session CSRF token, creating it on first use."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def register_middleware(app: Flask) -> None:
    """Register before/after request hooks on the application."""

    @app.before_request
    def _start_request() -> None:
        g.request_started_at = time.monotonic()

        # A reverse proxy terminates TLS on Render, so ProxyFix makes
        # request.is_secure accurate. Mark the session cookie Secure only for
        # HTTPS requests (and never for plain local HTTP), unless an explicit
        # SESSION_COOKIE_SECURE value was requested.
        if current_app.config["SESSION_COOKIE_SECURE_AUTO"]:
            current_app.config["SESSION_COOKIE_SECURE"] = request.is_secure

        # Public demonstration mode is strictly read-only. This runs before
        # API-key and CSRF checks so every state-changing route — web form or
        # JSON API — is blocked with the same clear 403 response. Local
        # development (DEMO_MODE=false) keeps full CRUD functionality.
        if current_app.config["DEMO_MODE"] and request.method in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            raise ForbiddenError(
                "Demonstration mode is read-only. Changes are disabled on this "
                "public demo. Run the project locally to test create, edit and delete."
            )

        # Optional API access control. Health and readiness stay public so
        # monitoring systems do not need the API key.
        if request.path.startswith("/api"):
            expected_key = current_app.config.get("API_KEY")
            if expected_key:
                supplied_key = request.headers.get("X-API-Key", "")
                if not secrets.compare_digest(str(supplied_key), str(expected_key)):
                    raise ForbiddenError("Invalid or missing API key.")

        # CSRF protection applies to browser form submissions. JSON API calls
        # are exempt because a browser cannot forge a JSON cross-origin request
        # without a CORS preflight; API access is controlled by the API key.
        if (
            current_app.config["CSRF_ENABLED"]
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and not request.path.startswith("/api")
        ):
            supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
            expected_token = session.get("csrf_token", "")
            if not expected_token or not secrets.compare_digest(str(supplied), expected_token):
                raise ForbiddenError("CSRF token is missing or invalid. Please reload the page.")

    @app.after_request
    def _finish_request(response):
        started = getattr(g, "request_started_at", None)
        endpoint = request.endpoint or "unknown"
        if started is not None:
            duration = time.monotonic() - started
            if current_app.config["METRICS_ENABLED"] and endpoint != "system.metrics":
                observe_request(request.method, endpoint, response.status_code, duration)
            current_app.logger.info(
                "http_request",
                extra={
                    "method": request.method,
                    "path": request.path,
                    "endpoint": endpoint,
                    "status": response.status_code,
                    "duration_ms": round(duration * 1000, 2),
                },
            )

        if current_app.config["SECURE_HEADERS_ENABLED"]:
            for header, value in SECURE_HEADERS.items():
                response.headers.setdefault(header, value)
            if request.is_secure:
                response.headers.setdefault(
                    "Strict-Transport-Security",
                    "max-age=31536000; includeSubDomains",
                )
        return response
