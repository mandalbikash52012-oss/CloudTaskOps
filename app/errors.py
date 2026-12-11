"""Centralised application errors and Flask error handlers."""

from __future__ import annotations

from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    """Base class for expected, safely-reportable application errors."""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details: dict[str, Any] = details or {}


class ValidationError(AppError):
    """Raised when user-supplied data fails validation (HTTP 400)."""

    status_code = 400
    code = "validation_error"


class NotFoundError(AppError):
    """Raised when a requested resource does not exist (HTTP 404)."""

    status_code = 404
    code = "not_found"


class ForbiddenError(AppError):
    """Raised when a request is not permitted (HTTP 403)."""

    status_code = 403
    code = "forbidden"


class UnsupportedMediaTypeError(AppError):
    """Raised when an API request does not send JSON (HTTP 415)."""

    status_code = 415
    code = "unsupported_media_type"


def expects_json() -> bool:
    """Decide whether the current request should receive a JSON error body."""
    return (
        request.path.startswith("/api")
        or request.path in {"/health", "/ready", "/metrics"}
        or request.is_json
    )


def json_error(
    status: int, code: str, message: str, details: dict[str, Any] | None = None
) -> tuple[Any, int]:
    """Build a consistent JSON error envelope."""
    error: dict[str, Any] = {"code": code, "message": message}
    if details:
        error["details"] = details
    return jsonify({"success": False, "error": error}), status


def html_error(status: int, code: str, message: str) -> tuple[Any, int]:
    """Build a friendly HTML error page for browser requests."""
    return (
        render_template("error.html", status=status, code=code, message=message),
        status,
    )


def error_response(status: int, code: str, message: str, details: dict[str, Any] | None = None):
    """Return the appropriate error representation for the current request."""
    if expects_json():
        return json_error(status, code, message, details)
    return html_error(status, code, message)


def register_error_handlers(app: Flask) -> None:
    """Attach all error handlers to the Flask application."""

    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        code = exc.name.lower().replace(" ", "_")
        return error_response(exc.code or 500, code, exc.description or exc.name)

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        app.logger.exception(
            "unhandled_exception",
            extra={
                "path": request.path,
                "method": request.method,
                "error_type": type(exc).__name__,
            },
        )
        return error_response(
            500,
            "internal_error",
            "An unexpected error occurred. Please try again later.",
        )
