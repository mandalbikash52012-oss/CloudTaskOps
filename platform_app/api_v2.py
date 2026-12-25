"""Version 2 REST API: non-mutating AI incident triage.

Authentication accepts a bearer API token or an authenticated session with a
valid CSRF token (for the browser UI). In ``PUBLIC_DEMO`` mode this single
endpoint is allowed without a token because it performs read-only analysis and
never writes to the database.
"""

from __future__ import annotations

import time

from flask import Blueprint, abort, current_app, g, jsonify, request
from flask_login import current_user

from .ai_triage import analyze_incident
from .api import _RATE, _RATE_LOCK, RATE_LIMIT
from .extensions import db
from .models import ApiToken, Incident, Membership, User
from .security import hash_api_token, validate_csrf

api_v2_bp = Blueprint("platform_api_v2", __name__, url_prefix="/api/v2")


def _rate_limit(key: str) -> None:
    """Apply the same per-minute budget as the v1 API, keyed by caller."""
    now = time.monotonic()
    with _RATE_LOCK:
        hits = [t for t in _RATE[key] if now - t < 60]
        hits.append(now)
        _RATE[key] = hits
    if len(hits) > RATE_LIMIT:
        abort(429, description="Rate limit exceeded.")


@api_v2_bp.before_request
def _authenticate_v2() -> None:
    if current_app.config.get("PUBLIC_DEMO", False) and request.endpoint == (
        "platform_api_v2.incident_triage"
    ):
        # Anonymous demo access stays available but bounded per client IP.
        _rate_limit(f"demo-triage:{request.remote_addr or 'unknown'}")
        return

    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        token_hash = hash_api_token(header[7:].strip())
        token = ApiToken.query.filter_by(token_hash=token_hash).first()
        if token is None:
            abort(401, description="Invalid API token.")
        user = db.session.get(User, token.user_id)
        if user is None or not user.is_active:
            abort(401, description="Token owner is inactive.")
        g.api_user = user
        _rate_limit(f"token:{token.id}")
        token.last_used_at = db.func.now()
        db.session.commit()
        return

    if current_user.is_authenticated and validate_csrf():
        g.api_user = current_user
        _rate_limit(f"user:{current_user.id}")
        return

    abort(401, description="Bearer API token or authenticated session with CSRF token required.")


@api_v2_bp.errorhandler(404)
def _not_found(_exc):
    return jsonify({"success": False, "error": {"code": "not_found", "message": "Not found."}}), 404


def _require_member(workspace_id: int) -> None:
    user = getattr(g, "api_user", None) or (current_user if current_user.is_authenticated else None)
    if user is None:
        abort(403)
    if not Membership.query.filter_by(workspace_id=workspace_id, user_id=user.id).first():
        abort(403)


@api_v2_bp.post("/incidents/<int:incident_id>/triage")
def incident_triage(incident_id: int):
    """Return an AI-assisted triage summary without modifying any records."""
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        abort(404)
    _require_member(incident.workspace_id)
    result = analyze_incident(incident.title, incident.description, incident.severity)
    return jsonify(
        {
            "success": True,
            "data": {"incident_id": incident.id, **result},
        }
    )
