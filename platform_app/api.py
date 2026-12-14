"""Versioned REST API for the authenticated platform."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict
from functools import wraps
from pathlib import Path
from threading import Lock
from typing import Any

from flask import Blueprint, abort, current_app, g, jsonify, render_template, request

from .extensions import db
from .jobs import enqueue
from .models import (
    ApiToken,
    CheckResult,
    DeploymentEvent,
    Incident,
    Membership,
    Notification,
    Project,
    Service,
    Task,
    User,
    Workspace,
)
from .notifications import send_pref_email
from .security import hash_api_token, require_platform_admin, role_rank

api_bp = Blueprint("platform_api", __name__, url_prefix="/api/v1")

OPENAPI_SPEC = Path(__file__).resolve().parent.parent / "docs" / "platform-openapi.yaml"
_spec_cache: dict[str, Any] | None = None

_RATE: dict[str, list[float]] = defaultdict(list)
_RATE_LOCK = Lock()
RATE_LIMIT = 120  # requests per minute per API token


@api_bp.before_request
def _authenticate() -> None:
    if request.endpoint in {
        "platform_api.status",
        "platform_api.github_webhook",
        "platform_api.openapi_json",
        "platform_api.api_docs",
    }:
        return
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        abort(401, description="Bearer API token required.")
    token_hash = hash_api_token(header[7:].strip())
    token = ApiToken.query.filter_by(token_hash=token_hash).first()
    if token is None:
        abort(401, description="Invalid API token.")
    g.api_user = db.session.get(User, token.user_id)
    if g.api_user is None or not g.api_user.is_active:
        abort(401, description="Token owner is inactive.")

    key = f"token:{token.id}"
    now = time.monotonic()
    with _RATE_LOCK:
        hits = [t for t in _RATE[key] if now - t < 60]
        hits.append(now)
        _RATE[key] = hits
    if len(hits) > RATE_LIMIT:
        abort(429, description="Rate limit exceeded.")
    token.last_used_at = db.func.now()
    db.session.commit()


@api_bp.errorhandler(404)
def _not_found(_exc):
    return jsonify({"success": False, "error": {"code": "not_found", "message": "Not found."}}), 404


def _ok(data: Any, status: int = 200, message: str | None = None):
    body: dict[str, Any] = {"success": True, "data": data}
    if message:
        body["message"] = message
    return jsonify(body), status


def _membership(workspace_id: int) -> Membership:
    membership = Membership.query.filter_by(
        workspace_id=workspace_id, user_id=g.api_user.id
    ).first()
    if membership is None:
        abort(403)
    return membership


def _json_body() -> dict[str, Any]:
    if not request.is_json:
        abort(415, description="Expected application/json.")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400, description="Invalid JSON object.")
    return body


def _pagination(query):
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(request.args.get("per_page", 20, type=int) or 20, 100)
    result = query.paginate(page=page, per_page=per_page, error_out=False)
    return result.items, {
        "page": result.page,
        "per_page": result.per_page,
        "total": result.total,
        "pages": result.pages,
    }


def admin_or_admin_token_required(view):
    """Allow a platform-admin session or an API token owned by an admin."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        header = request.headers.get("Authorization", "")
        if header.startswith("Bearer "):
            token_hash = hash_api_token(header[7:].strip())
            token = ApiToken.query.filter_by(token_hash=token_hash).first()
            if token is None:
                abort(401, description="Invalid API token.")
            token_user = db.session.get(User, token.user_id)
            if token_user is None or not token_user.is_active:
                abort(401, description="Token owner is inactive.")
            if token_user.role != "admin":
                abort(403, description="Administrator access required.")
            g.api_user = token_user
        else:
            # Aborts 403 for anonymous users and non-admin sessions alike.
            require_platform_admin()
        return view(*args, **kwargs)

    return wrapped


def _load_openapi_spec() -> dict[str, Any]:
    global _spec_cache  # noqa: PLW0603 - process-local parsed-spec cache
    if _spec_cache is None:
        try:
            import yaml  # optional runtime dependency for the docs endpoint
        except ImportError:  # pragma: no cover - depends on deployment
            abort(503, description="OpenAPI parser (PyYAML) is unavailable.")
        try:
            with OPENAPI_SPEC.open(encoding="utf-8") as handle:
                loaded = yaml.safe_load(handle)
        except OSError:  # pragma: no cover - packaged file always present
            abort(503, description="OpenAPI specification is unavailable.")
        if not isinstance(loaded, dict):
            abort(503, description="OpenAPI specification is invalid.")
        _spec_cache = loaded
    return _spec_cache


@api_bp.get("/openapi.json")
@admin_or_admin_token_required
def openapi_json():
    """Parsed OpenAPI document for the local Swagger UI."""
    return jsonify(_load_openapi_spec())


@api_bp.get("/docs")
@admin_or_admin_token_required
def api_docs():
    """Local Swagger UI (assets are vendored, no CDN at runtime)."""
    return render_template("api_docs.html")


@api_bp.get("/status")
def status():
    from . import __version__

    return _ok({"service": "cloudtaskops-platform", "version": __version__, "status": "ok"})


@api_bp.get("/workspaces")
def list_workspaces():
    rows = Membership.query.filter_by(user_id=g.api_user.id).all()
    data = [
        {
            "id": row.workspace_id,
            "name": db.session.get(Workspace, row.workspace_id).name,
            "role": row.role,
        }
        for row in rows
    ]
    return _ok(data)


@api_bp.post("/workspaces")
def create_workspace():
    body = _json_body()
    name = (body.get("name") or "").strip()
    slug = (body.get("slug") or "").strip().lower() or name.lower().replace(" ", "-")
    if not name or len(name) > 120 or Workspace.query.filter_by(slug=slug).first():
        abort(400, description="Invalid or duplicate workspace.")
    workspace = Workspace(name=name, slug=slug, owner_id=g.api_user.id)
    db.session.add(workspace)
    db.session.commit()
    db.session.add(Membership(workspace_id=workspace.id, user_id=g.api_user.id, role="owner"))
    db.session.commit()
    return _ok({"id": workspace.id, "name": workspace.name, "slug": workspace.slug}, 201)


@api_bp.get("/workspaces/<int:workspace_id>/projects")
def list_projects(workspace_id: int):
    _membership(workspace_id)
    items, meta = _pagination(
        Project.query.filter_by(workspace_id=workspace_id).order_by(Project.id)
    )
    return _ok(
        {"items": [{"id": p.id, "name": p.name, "status": p.status} for p in items], "meta": meta}
    )


@api_bp.post("/workspaces/<int:workspace_id>/projects")
def create_project(workspace_id: int):
    if role_rank(_membership(workspace_id).role) < 1:
        abort(403)
    body = _json_body()
    name = (body.get("name") or "").strip()
    if not name or len(name) > 160:
        abort(400)
    project = Project(
        workspace_id=workspace_id,
        name=name,
        description=str(body.get("description", ""))[:2000],
        created_by=g.api_user.id,
    )
    db.session.add(project)
    db.session.commit()
    return _ok({"id": project.id, "name": project.name}, 201)


@api_bp.get("/workspaces/<int:workspace_id>/tasks")
def list_tasks(workspace_id: int):
    _membership(workspace_id)
    query = Task.query.filter_by(workspace_id=workspace_id)
    status = request.args.get("status")
    priority = request.args.get("priority")
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    items, meta = _pagination(query.order_by(Task.id.desc()))
    return _ok(
        {
            "items": [
                {
                    "id": t.id,
                    "title": t.title,
                    "status": t.status,
                    "priority": t.priority,
                    "project_id": t.project_id,
                    "assignee_id": t.assignee_id,
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                }
                for t in items
            ],
            "meta": meta,
        }
    )


@api_bp.post("/workspaces/<int:workspace_id>/tasks")
def create_task(workspace_id: int):
    if role_rank(_membership(workspace_id).role) < 1:
        abort(403)
    body = _json_body()
    title = (body.get("title") or "").strip()
    project_id = body.get("project_id")
    project = db.session.get(Project, project_id) if project_id else None
    if not title or len(title) > 200 or project is None or project.workspace_id != workspace_id:
        abort(400)
    assignee = body.get("assignee_id")
    if (
        assignee
        and not Membership.query.filter_by(workspace_id=workspace_id, user_id=assignee).first()
    ):
        abort(400, description="Assignee must be a member of this workspace.")
    task = Task(
        workspace_id=workspace_id,
        project_id=project.id,
        title=title,
        description=str(body.get("description", ""))[:4000],
        status=body.get("status", "todo"),
        priority=body.get("priority", "medium"),
        assignee_id=assignee,
        created_by=g.api_user.id,
    )
    if task.status not in {"todo", "in_progress", "review", "done"} or task.priority not in {
        "low",
        "medium",
        "high",
        "critical",
    }:
        abort(400)
    db.session.add(task)
    db.session.commit()
    if task.assignee_id:
        send_pref_email(
            int(task.assignee_id),
            "email_task",
            "Task assigned",
            f"You were assigned '{task.title}' via the API.",
        )
    return _ok({"id": task.id, "title": task.title}, 201)


@api_bp.get("/tasks/<int:task_id>")
def get_task(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    _membership(task.workspace_id)
    return _ok(
        {
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "status": task.status,
            "priority": task.priority,
            "project_id": task.project_id,
            "assignee_id": task.assignee_id,
        }
    )


@api_bp.patch("/tasks/<int:task_id>")
def update_task(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    if role_rank(_membership(task.workspace_id).role) < 1:
        abort(403)
    body = _json_body()
    for field in ("title", "description", "status", "priority"):
        if field in body:
            setattr(task, field, body[field])
    if task.status not in {"todo", "in_progress", "review", "done"} or task.priority not in {
        "low",
        "medium",
        "high",
        "critical",
    }:
        abort(400)
    db.session.commit()
    return _ok({"id": task.id, "status": task.status})


@api_bp.delete("/tasks/<int:task_id>")
def delete_task(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    if role_rank(_membership(task.workspace_id).role) < 2:
        abort(403)
    db.session.delete(task)
    db.session.commit()
    return _ok({"deleted": True})


@api_bp.get("/workspaces/<int:workspace_id>/incidents")
def list_incidents(workspace_id: int):
    _membership(workspace_id)
    items, meta = _pagination(
        Incident.query.filter_by(workspace_id=workspace_id).order_by(Incident.id.desc())
    )
    return _ok(
        {
            "items": [
                {
                    "id": i.id,
                    "title": i.title,
                    "severity": i.severity,
                    "status": i.status,
                    "service_id": i.service_id,
                }
                for i in items
            ],
            "meta": meta,
        }
    )


@api_bp.post("/workspaces/<int:workspace_id>/incidents")
def create_incident(workspace_id: int):
    if role_rank(_membership(workspace_id).role) < 1:
        abort(403)
    body = _json_body()
    title = (body.get("title") or "").strip()
    severity = body.get("severity", "SEV3")
    if not title or severity not in {"SEV1", "SEV2", "SEV3", "SEV4"}:
        abort(400)
    service_id = body.get("service_id")
    owner_id = body.get("owner_id")
    if service_id and not Service.query.filter_by(id=service_id, workspace_id=workspace_id).first():
        abort(400, description="Service must belong to this workspace.")
    if (
        owner_id
        and not Membership.query.filter_by(workspace_id=workspace_id, user_id=owner_id).first()
    ):
        abort(400, description="Owner must be a member of this workspace.")
    incident = Incident(
        workspace_id=workspace_id,
        title=title,
        description=str(body.get("description", ""))[:4000],
        severity=severity,
        service_id=service_id,
        owner_id=owner_id,
        created_by=g.api_user.id,
    )
    db.session.add(incident)
    db.session.commit()
    if incident.owner_id:
        send_pref_email(
            int(incident.owner_id),
            "email_incident",
            f"New incident: {incident.title}",
            f"Incident {incident.severity} '{incident.title}' was assigned to you via the API.",
        )
    return _ok({"id": incident.id, "title": incident.title}, 201)


@api_bp.patch("/incidents/<int:incident_id>")
def update_incident(incident_id: int):
    incident = db.session.get(Incident, incident_id) or abort(404)
    if role_rank(_membership(incident.workspace_id).role) < 1:
        abort(403)
    body = _json_body()
    status = body.get("status")
    if status and status not in {"open", "investigating", "mitigated", "resolved"}:
        abort(400)
    if status:
        incident.status = status
        if status == "resolved":
            from .models import IncidentEvent, utcnow

            incident.resolved_at = utcnow()
            incident.resolution_notes = str(body.get("resolution_notes", ""))[:4000]
            db.session.add(
                IncidentEvent(
                    incident_id=incident.id,
                    actor_id=g.api_user.id,
                    message=f"Status changed to {status} via API.",
                )
            )
    db.session.commit()
    return _ok({"id": incident.id, "status": incident.status})


@api_bp.get("/workspaces/<int:workspace_id>/services")
def list_services(workspace_id: int):
    _membership(workspace_id)
    items = Service.query.filter_by(workspace_id=workspace_id).all()
    return _ok(
        [
            {
                "id": s.id,
                "name": s.name,
                "url": s.url,
                "enabled": s.enabled,
                "last_ok": s.last_ok,
                "last_status_code": s.last_status_code,
                "consecutive_failures": s.consecutive_failures,
            }
            for s in items
        ]
    )


@api_bp.get("/services/<int:service_id>/checks")
def service_checks(service_id: int):
    service = db.session.get(Service, service_id) or abort(404)
    _membership(service.workspace_id)
    items, meta = _pagination(
        CheckResult.query.filter_by(service_id=service_id).order_by(CheckResult.id.desc())
    )
    return _ok(
        {
            "items": [
                {
                    "ok": c.ok,
                    "status_code": c.status_code,
                    "response_ms": c.response_ms,
                    "checked_at": c.checked_at.isoformat(),
                }
                for c in items
            ],
            "meta": meta,
        }
    )


@api_bp.get("/workspaces/<int:workspace_id>/deployments")
def list_deployments(workspace_id: int):
    _membership(workspace_id)
    items, meta = _pagination(
        DeploymentEvent.query.filter_by(workspace_id=workspace_id).order_by(
            DeploymentEvent.id.desc()
        )
    )
    return _ok(
        {
            "items": [
                {
                    "id": e.id,
                    "event": e.event,
                    "repository": e.repository,
                    "branch": e.branch,
                    "commit_sha": e.commit_sha,
                    "conclusion": e.conclusion,
                    "received_at": e.received_at.isoformat(),
                }
                for e in items
            ],
            "meta": meta,
        }
    )


@api_bp.get("/notifications")
def list_notifications():
    items, meta = _pagination(
        Notification.query.filter_by(user_id=g.api_user.id).order_by(Notification.id.desc())
    )
    return _ok(
        {
            "items": [
                {"id": n.id, "title": n.title, "message": n.message, "is_read": n.is_read}
                for n in items
            ],
            "meta": meta,
        }
    )


@api_bp.get("/workspaces/<int:workspace_id>/reports")
def reports(workspace_id: int):
    _membership(workspace_id)
    tasks = Task.query.filter_by(workspace_id=workspace_id).all()
    incidents = Incident.query.filter_by(workspace_id=workspace_id).all()
    resolved = [i for i in incidents if i.resolved_at]
    mttr = (
        round(
            sum((i.resolved_at - i.created_at).total_seconds() for i in resolved)
            / len(resolved)
            / 60,
            1,
        )
        if resolved
        else None
    )
    return _ok(
        {
            "tasks_total": len(tasks),
            "tasks_done": sum(1 for t in tasks if t.is_done),
            "incidents_total": len(incidents),
            "mttr_minutes": mttr,
        }
    )


@api_bp.post("/webhooks/github")
def github_webhook():
    secret = None

    secret = current_app.config.get("GITHUB_WEBHOOK_SECRET")
    if not secret:
        return jsonify(
            {
                "success": False,
                "error": {
                    "code": "not_configured",
                    "message": "GITHUB_WEBHOOK_SECRET is not configured.",
                },
            }
        ), 503
    signature = request.headers.get("X-Hub-Signature-256", "")
    payload_bytes = request.get_data()
    expected = "sha256=" + hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return jsonify(
            {
                "success": False,
                "error": {
                    "code": "invalid_signature",
                    "message": "Webhook signature verification failed.",
                },
            }
        ), 401

    delivery_id = request.headers.get("X-GitHub-Delivery", "")
    if not delivery_id:
        abort(400, description="Missing delivery id.")
    if DeploymentEvent.query.filter_by(delivery_id=delivery_id).first():
        return jsonify({"success": True, "message": "Duplicate delivery ignored."}), 200

    payload = request.get_json(silent=True) or {}
    event = request.headers.get("X-GitHub-Event", "unknown")
    repo = (payload.get("repository") or {}).get("full_name", "")
    workflow_run = payload.get("workflow_run") or {}
    deployment = payload.get("deployment") or {}
    configured_workspace_id = current_app.config.get("WEBHOOK_WORKSPACE_ID")
    workspace = (
        db.session.get(Workspace, configured_workspace_id)
        if configured_workspace_id
        else Workspace.query.order_by(Workspace.id).first()
    )
    record = DeploymentEvent(
        delivery_id=delivery_id,
        workspace_id=workspace.id if workspace else None,
        event=event,
        repository=repo,
        branch=workflow_run.get("head_branch") or deployment.get("ref") or "",
        commit_sha=workflow_run.get("head_sha") or deployment.get("sha") or "",
        workflow=workflow_run.get("name") or "",
        conclusion=workflow_run.get("conclusion") or "",
    )
    db.session.add(record)
    db.session.commit()

    if record.conclusion == "failure":
        workspace = Workspace.query.order_by(Workspace.id).first()
        if workspace:
            enqueue(
                "deployment_failed",
                {"workspace_id": workspace.id, "message": f"{repo} {record.workflow} failed."},
                f"deploy-fail:{delivery_id}",
                workspace.id,
            )
    return jsonify({"success": True, "message": "Event recorded."}), 202
