"""Authentication, authorisation and audit helpers for the platform."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import wraps
from typing import Any

from flask import abort, current_app, g, request, session
from flask_login import current_user
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .models import AuditLog, LoginAttempt, Membership, Workspace

ROLE_RANK = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}


def get_csrf_token() -> str:
    """Return the session CSRF token, creating it on first use."""
    if "platform_csrf" not in session:
        session["platform_csrf"] = secrets.token_urlsafe(32)
    return session["platform_csrf"]


def validate_csrf() -> bool:
    """Compare the submitted token with the session token in constant time."""
    supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    expected = session.get("platform_csrf", "")
    return bool(expected) and secrets.compare_digest(str(supplied), expected)


def hash_password(password: str) -> str:
    """Hash a password with Werkzeug's scrypt-based default."""
    return generate_password_hash(password)


def verify_password(hash_value: str, password: str) -> bool:
    return check_password_hash(hash_value, password)


def role_rank(role: str) -> int:
    return ROLE_RANK.get(role, -1)


def is_login_locked(identity: str, ip_address: str) -> bool:
    """Return True after too many recent failed logins for an identity or IP."""
    window = datetime.now(UTC) - timedelta(minutes=current_app.config["LOGIN_LOCKOUT_MINUTES"])
    window = window.replace(tzinfo=None)
    failures = (
        LoginAttempt.query.filter(
            LoginAttempt.created_at >= window,
            LoginAttempt.successful.is_(False),
        )
        .filter(
            (LoginAttempt.identity == identity.lower()) | (LoginAttempt.ip_address == ip_address)
        )
        .count()
    )
    return failures >= current_app.config["MAX_LOGIN_ATTEMPTS"]


def record_login_attempt(identity: str, ip_address: str, successful: bool) -> None:
    db.session.add(
        LoginAttempt(
            identity=identity.lower(),
            ip_address=ip_address,
            successful=successful,
        )
    )
    db.session.commit()


def membership_for(workspace_id: int) -> Membership | None:
    """Return the current user's membership or None."""
    if not current_user.is_authenticated:
        return None
    return Membership.query.filter_by(workspace_id=workspace_id, user_id=current_user.id).first()


def require_workspace(workspace_id: int, minimum: str = "viewer") -> Workspace:
    """Return a workspace only if the current user has sufficient role."""
    membership = membership_for(workspace_id)
    if membership is None or role_rank(membership.role) < role_rank(minimum):
        abort(403)
    workspace = db.session.get(Workspace, workspace_id)
    if workspace is None:
        abort(404)
    g.workspace = workspace
    g.membership = membership
    return workspace


def require_platform_admin() -> None:
    """Restrict an endpoint to platform administrators."""
    if not current_user.is_authenticated or current_user.role != "admin":
        abort(403)


def platform_admin_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator restricting a view to platform administrators."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        require_platform_admin()
        return view(*args, **kwargs)

    return wrapped


def workspace_role_required(minimum: str) -> Callable[..., Any]:
    """Decorator enforcing a workspace role for route ``workspace_id``."""

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(workspace_id: int, *args: Any, **kwargs: Any) -> Any:
            require_workspace(workspace_id, minimum)
            return view(workspace_id, *args, **kwargs)

        return wrapped

    return decorator


def audit(action: str, target: str = "", workspace_id: int | None = None) -> None:
    """Append an audit record to the current transaction."""
    db.session.add(
        AuditLog(
            workspace_id=workspace_id,
            actor_id=current_user.id if current_user.is_authenticated else None,
            action=action,
            target=target[:200],
            ip_address=request.remote_addr,
        )
    )


def make_api_token() -> tuple[str, str]:
    """Return (plain_token, sha256_hash) for programmatic API access."""
    plain = secrets.token_urlsafe(32)
    return plain, hashlib.sha256(plain.encode()).hexdigest()


def hash_api_token(plain: str) -> str:
    return hashlib.sha256(plain.encode()).hexdigest()
