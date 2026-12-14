"""Server-rendered web interface for the authenticated platform."""

from __future__ import annotations

import csv
import io
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import generate_password_hash

from .extensions import db
from .jobs import process_once
from .metrics import get_metrics
from .models import (
    ApiToken,
    AuditLog,
    CheckResult,
    DeploymentEvent,
    Incident,
    IncidentComment,
    IncidentEvent,
    Job,
    Label,
    Membership,
    Notification,
    NotificationPreference,
    Project,
    Service,
    Task,
    TaskComment,
    User,
    Workspace,
    utcnow,
)
from .monitoring import UnsafeTargetError, check_url
from .notifications import send_pref_email
from .security import (
    audit,
    get_csrf_token,
    hash_password,
    is_login_locked,
    make_api_token,
    membership_for,
    platform_admin_required,
    record_login_attempt,
    require_platform_admin,
    require_workspace,
    validate_csrf,
    verify_password,
    workspace_role_required,
)

web_bp = Blueprint("platform", __name__, static_folder="static", static_url_path="/platform-static")

VALID_STATUSES = {"todo", "in_progress", "review", "done"}
VALID_PRIORITIES = {"low", "medium", "high", "critical"}
VALID_SEVERITIES = {"SEV1", "SEV2", "SEV3", "SEV4"}
VALID_INCIDENT_STATUSES = {"open", "investigating", "mitigated", "resolved"}


@web_bp.before_request
def _csrf_guard() -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not validate_csrf():
        abort(403, description="CSRF token is missing or invalid.")


@web_bp.context_processor
def _template_context() -> dict[str, Any]:
    return {
        "csrf_token": get_csrf_token(),
        "public_demo": bool(current_app.config.get("PUBLIC_DEMO", False)),
        "current_workspace": _active_workspace(),
        "unread_count": (
            Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
            if current_user.is_authenticated
            else 0
        ),
        "recent_notifications": (
            Notification.query.filter_by(user_id=current_user.id)
            .order_by(Notification.id.desc())
            .limit(5)
            .all()
            if current_user.is_authenticated
            else []
        ),
        "all_workspaces": (
            [
                db.session.get(Workspace, m.workspace_id)
                for m in Membership.query.filter_by(user_id=current_user.id).all()
            ]
            if current_user.is_authenticated
            else []
        ),
    }


def _active_workspace() -> Workspace | None:
    if not current_user.is_authenticated:
        return None
    workspace_id = session.get("active_workspace")
    if workspace_id:
        workspace = db.session.get(Workspace, int(workspace_id))
        if workspace and membership_for(workspace.id):
            return workspace
    membership = Membership.query.filter_by(user_id=current_user.id).first()
    if membership:
        session["active_workspace"] = membership.workspace_id
        return db.session.get(Workspace, membership.workspace_id)
    return None


def _user_workspace_ids() -> list[int]:
    return [m.workspace_id for m in Membership.query.filter_by(user_id=current_user.id).all()]


def _require_text(field: str, max_length: int = 200) -> str:
    value = (request.form.get(field) or "").strip()
    if not value or len(value) > max_length:
        abort(400, description=f"{field} is required and must be under {max_length} characters.")
    return value


def _parse_date(field: str):
    raw = (request.form.get(field) or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        abort(400, description="Date must be YYYY-MM-DD.")


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
@web_bp.route("/register", methods=["GET", "POST"])
def register():
    if not current_app.config["REGISTRATION_ENABLED"]:
        abort(403, description="Registration is disabled on this deployment.")
    if request.method == "GET":
        return render_template("auth.html", mode="register")
    email = (request.form.get("email") or "").strip().lower()
    name = _require_text("name", 120)
    password = request.form.get("password") or ""
    if len(password) < 10:
        flash("Password must be at least 10 characters.", "error")
        return redirect(url_for("platform.register"))
    if User.query.filter_by(email=email).first():
        flash("An account with that email already exists.", "error")
        return redirect(url_for("platform.register"))

    user = User(email=email, name=name, password_hash=hash_password(password))
    db.session.add(user)
    db.session.commit()
    workspace = Workspace(
        name=f"{name}'s workspace",
        slug=f"workspace-{user.id}-{secrets_slug()}",
        owner_id=user.id,
    )
    db.session.add(workspace)
    db.session.commit()
    db.session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
    if db.session.get(NotificationPreference, user.id) is None:
        db.session.add(NotificationPreference(user_id=user.id))
    audit("user.registered", user.email)
    db.session.commit()
    flash("Account created. Please sign in.", "success")
    return redirect(url_for("platform.login"))


def secrets_slug() -> str:
    import secrets

    return secrets.token_hex(3)


@web_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth.html", mode="login")
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    ip = request.remote_addr or "unknown"
    if is_login_locked(email, ip):
        flash("Too many failed attempts. Try again later.", "error")
        return redirect(url_for("platform.login"))
    user = User.query.filter_by(email=email).first()
    if user is None or not user.is_active or not verify_password(user.password_hash, password):
        record_login_attempt(email, ip, False)
        flash("Invalid email or password.", "error")
        return redirect(url_for("platform.login"))
    record_login_attempt(email, ip, True)
    session.clear()  # rotate pre-login session and CSRF token
    login_user(user)
    session.permanent = True
    audit("user.login", user.email)
    db.session.commit()
    return redirect(url_for("platform.overview"))


@web_bp.post("/logout")
@login_required
def logout():
    audit("user.logout", current_user.email)
    db.session.commit()
    logout_user()
    session.clear()
    flash("Signed out.", "success")
    return redirect(url_for("platform.login"))


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
@web_bp.get("/")
@login_required
def overview():
    """Render a genuine, database-derived operations overview."""
    active = _active_workspace()
    workspace_ids = [active.id] if active and membership_for(active.id) else _user_workspace_ids()
    day_count = request.args.get("days", 7, type=int) or 7
    day_count = 7 if day_count not in (7, 30, 90) else day_count

    tasks = Task.query.filter(Task.workspace_id.in_(workspace_ids)).all()
    projects = Project.query.filter(Project.workspace_id.in_(workspace_ids)).all()
    incidents = Incident.query.filter(Incident.workspace_id.in_(workspace_ids)).all()
    services = Service.query.filter(Service.workspace_id.in_(workspace_ids)).all()
    jobs = Job.query.filter(Job.workspace_id.in_(workspace_ids)).all()
    deployments = DeploymentEvent.query.filter(
        DeploymentEvent.workspace_id.in_(workspace_ids)
    ).all()
    service_ids = [s.id for s in services]
    checks = CheckResult.query.filter(CheckResult.service_id.in_(service_ids)).all()
    audit_events = (
        AuditLog.query.filter(AuditLog.workspace_id.in_(workspace_ids))
        .order_by(AuditLog.created_at.desc())
        .limit(8)
        .all()
    )

    today = utcnow().date()
    start = today - timedelta(days=day_count - 1)
    days = [start + timedelta(days=offset) for offset in range(day_count)]

    incident_series = [sum(1 for i in incidents if i.created_at.date() == day) for day in days]
    check_series = [
        (
            sum(1 for c in checks if c.checked_at.date() == day and c.ok),
            sum(1 for c in checks if c.checked_at.date() == day),
        )
        for day in days
    ]
    latency_series = [
        round(
            sum(c.response_ms or 0 for c in checks if c.checked_at.date() == day)
            / max(sum(1 for c in checks if c.checked_at.date() == day), 1),
            1,
        )
        for day in days
    ]

    resolved = [i for i in incidents if i.resolved_at and i.created_at.date() >= start]
    mttr_minutes = (
        round(
            sum((i.resolved_at - i.created_at).total_seconds() for i in resolved)
            / len(resolved)
            / 60,
            1,
        )
        if resolved
        else None
    )

    severity_counts = Counter(i.severity for i in incidents if i.created_at.date() >= start)
    task_status_counts = Counter(t.status for t in tasks)
    job_status_counts = Counter(j.status for j in jobs)
    completion = round(sum(1 for t in tasks if t.is_done) / len(tasks) * 100, 1) if tasks else None
    availability = round(sum(1 for c in checks if c.ok) / len(checks) * 100, 1) if checks else None

    project_progress = []
    for project in projects:
        project_tasks = [t for t in tasks if t.project_id == project.id]
        done = sum(1 for t in project_tasks if t.is_done)
        pct = round(done / len(project_tasks) * 100, 1) if project_tasks else 0.0
        project_progress.append((project, len(project_tasks), pct))

    metrics = get_metrics()

    def _counter_total(metric) -> float:
        children = getattr(metric, "_metrics", None) or getattr(metric, "_values", None) or {}
        return sum(float(child._value.get()) for child in children.values())

    # Labelled Prometheus metrics expose one child per label combination.
    app_requests = _counter_total(metrics.http_requests) if metrics else 0
    app_errors = _counter_total(metrics.http_errors) if metrics else 0
    histogram_children = (
        list(getattr(metrics.http_duration, "_metrics", {}).values()) if metrics else []
    )
    duration_sum = sum(float(child._sum.get()) for child in histogram_children)
    # prometheus_client stores per-bucket counts; their sum is the observation count.
    duration_count = sum(
        float(bucket.get()) for child in histogram_children for bucket in child._buckets
    )
    app_avg_ms = (
        round(duration_sum / duration_count * 1000, 1) if duration_sum and duration_count else None
    )

    stats = {
        "active_projects": sum(1 for p in projects if p.status == "active"),
        "open_tasks": sum(1 for t in tasks if not t.is_done),
        "open_incidents": sum(1 for i in incidents if i.status != "resolved"),
        "healthy_services": sum(1 for s in services if s.last_ok is True),
        "services_total": len(services),
        "failed_jobs": job_status_counts.get("failed", 0),
        "unread": Notification.query.filter_by(user_id=current_user.id, is_read=False).count(),
        "completion": completion,
        "availability": availability,
        "mttr": mttr_minutes,
        "app_requests": int(app_requests) if app_requests else 0,
        "app_errors": int(app_errors) if app_errors else 0,
        "app_avg_ms": app_avg_ms,
        "deployments": len(deployments),
    }
    return render_template(
        "overview.html",
        stats=stats,
        days=[day.isoformat() for day in days],
        day_count=day_count,
        incident_series=incident_series,
        check_series=check_series,
        latency_series=latency_series,
        severity_counts=severity_counts,
        task_status_counts=task_status_counts,
        job_status_counts=job_status_counts,
        project_progress=project_progress,
        services=services,
        recent_incidents=sorted(
            incidents, key=lambda i: i.created_at or datetime.min, reverse=True
        )[:5],
        recent_deployments=sorted(
            deployments, key=lambda d: d.received_at or datetime.min, reverse=True
        )[:5],
        audit_events=audit_events,
        recent_jobs=sorted(jobs, key=lambda j: j.created_at or datetime.min, reverse=True)[:5],
        has_checks=bool(checks),
        has_data=bool(projects or tasks or incidents or services or checks or jobs or deployments),
    )


# ---------------------------------------------------------------------------
# Workspaces
# ---------------------------------------------------------------------------
@web_bp.get("/workspaces")
@login_required
def workspaces():
    memberships = Membership.query.filter_by(user_id=current_user.id).all()
    workspace_map = {w.id: w for w in Workspace.query.all()}
    return render_template("workspaces.html", memberships=memberships, workspace_map=workspace_map)


@web_bp.route("/workspaces/new", methods=["GET", "POST"])
@login_required
def workspace_new():
    if request.method == "GET":
        return render_template("workspace_new.html")
    name = _require_text("name", 120)
    slug = (request.form.get("slug") or "").strip().lower() or name.lower().replace(" ", "-")
    if Workspace.query.filter_by(slug=slug).first():
        flash("That workspace slug is already taken.", "error")
        return redirect(url_for("platform.workspace_new"))
    workspace = Workspace(name=name, slug=slug, owner_id=current_user.id)
    db.session.add(workspace)
    db.session.commit()
    db.session.add(Membership(workspace_id=workspace.id, user_id=current_user.id, role="owner"))
    if db.session.get(NotificationPreference, current_user.id) is None:
        db.session.add(NotificationPreference(user_id=current_user.id))
    audit("workspace.created", name, workspace.id)
    db.session.commit()
    session["active_workspace"] = workspace.id
    return redirect(url_for("platform.workspace_detail", workspace_id=workspace.id))


@web_bp.get("/workspaces/<int:workspace_id>")
@login_required
def workspace_detail(workspace_id: int):
    workspace = require_workspace(workspace_id)
    session["active_workspace"] = workspace.id
    return render_template(
        "workspace_detail.html",
        workspace=workspace,
        project_count=Project.query.filter_by(workspace_id=workspace.id).count(),
        task_count=Task.query.filter_by(workspace_id=workspace.id).count(),
        incident_count=Incident.query.filter_by(workspace_id=workspace.id, status="open").count(),
        service_count=Service.query.filter_by(workspace_id=workspace.id).count(),
    )


@web_bp.post("/workspaces/<int:workspace_id>/invite")
@login_required
@workspace_role_required("admin")
def workspace_invite(workspace_id: int):
    email = (request.form.get("email") or "").strip().lower()
    role = request.form.get("role", "member")
    if role not in {"admin", "member", "viewer"}:
        abort(400)
    user = User.query.filter_by(email=email).first()
    if user is None:
        flash("No user exists with that email. Ask them to register first.", "error")
    elif Membership.query.filter_by(workspace_id=workspace_id, user_id=user.id).first():
        flash("That user is already a member.", "error")
    else:
        db.session.add(Membership(workspace_id=workspace_id, user_id=user.id, role=role))
        db.session.add(
            Notification(
                user_id=user.id,
                workspace_id=workspace_id,
                title="Workspace invitation",
                message=f"You were added to {g.workspace.name} as {role}.",
                kind="invitation",
            )
        )
        audit("workspace.member_added", email, workspace_id)
        db.session.commit()
        flash("Member added.", "success")
    return redirect(url_for("platform.team", workspace_id=workspace_id))


@web_bp.post("/workspaces/<int:workspace_id>/switch")
@login_required
def workspace_switch(workspace_id: int):
    require_workspace(workspace_id)
    session["active_workspace"] = workspace_id
    return redirect(url_for("platform.overview"))


# ---------------------------------------------------------------------------
# Projects and tasks
# ---------------------------------------------------------------------------
@web_bp.get("/workspaces/<int:workspace_id>/projects")
@login_required
def projects(workspace_id: int):
    workspace = require_workspace(workspace_id)
    items = (
        Project.query.filter_by(workspace_id=workspace_id).order_by(Project.created_at.desc()).all()
    )
    task_counts = {
        project.id: Task.query.filter_by(project_id=project.id).count() for project in items
    }
    return render_template(
        "projects.html", workspace=workspace, projects=items, task_counts=task_counts
    )


@web_bp.route("/workspaces/<int:workspace_id>/projects/new", methods=["GET", "POST"])
@login_required
@workspace_role_required("member")
def project_new(workspace_id: int):
    workspace = require_workspace(workspace_id, "member")
    if request.method == "GET":
        return render_template("project_new.html", workspace=workspace)
    name = _require_text("name", 160)
    project = Project(
        workspace_id=workspace_id,
        name=name,
        description=(request.form.get("description") or "").strip()[:2000],
        created_by=current_user.id,
    )
    db.session.add(project)
    audit("project.created", name, workspace_id)
    db.session.commit()
    return redirect(url_for("platform.project_detail", project_id=project.id))


@web_bp.get("/projects/<int:project_id>")
@login_required
def project_detail(project_id: int):
    project = db.session.get(Project, project_id) or abort(404)
    require_workspace(project.workspace_id)
    tasks = Task.query.filter_by(project_id=project_id).all()
    progress = round(sum(1 for t in tasks if t.is_done) / len(tasks) * 100, 1) if tasks else 0.0
    return render_template("project_detail.html", project=project, tasks=tasks, progress=progress)


@web_bp.get("/workspaces/<int:workspace_id>/tasks")
@login_required
def tasks(workspace_id: int):
    workspace = require_workspace(workspace_id)
    query = Task.query.filter_by(workspace_id=workspace_id)
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")
    search = (request.args.get("q") or "").strip()
    if status in VALID_STATUSES:
        query = query.filter(Task.status == status)
    if priority in VALID_PRIORITIES:
        query = query.filter(Task.priority == priority)
    if search:
        query = query.filter(Task.title.ilike(f"%{search}%"))
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    paginated = query.order_by(Task.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    members = User.query.join(Membership).filter(Membership.workspace_id == workspace_id).all()
    return render_template(
        "tasks.html",
        workspace=workspace,
        tasks=paginated.items,
        pagination=paginated,
        members=members,
        assignee_names={u.id: u.name for u in members},
        filters={"status": status, "priority": priority, "q": search},
    )


@web_bp.route("/workspaces/<int:workspace_id>/tasks/new", methods=["GET", "POST"])
@login_required
@workspace_role_required("member")
def task_new(workspace_id: int):
    workspace = require_workspace(workspace_id, "member")
    projects = Project.query.filter_by(workspace_id=workspace_id).all()
    members = User.query.join(Membership).filter(Membership.workspace_id == workspace_id).all()
    if request.method == "GET":
        return render_template(
            "task_new.html", workspace=workspace, projects=projects, members=members
        )
    project_id = request.form.get("project_id", type=int)
    project = db.session.get(Project, project_id) if project_id else None
    if project is None or project.workspace_id != workspace_id:
        abort(400)
    status = request.form.get("status", "todo")
    priority = request.form.get("priority", "medium")
    if status not in VALID_STATUSES or priority not in VALID_PRIORITIES:
        abort(400)
    assignee = request.form.get("assignee_id", type=int) or None
    if (
        assignee
        and not Membership.query.filter_by(workspace_id=workspace_id, user_id=assignee).first()
    ):
        abort(400)
    task = Task(
        workspace_id=workspace_id,
        project_id=project_id,
        title=_require_text("title", 200),
        description=(request.form.get("description") or "").strip()[:4000],
        status=status,
        priority=priority,
        due_date=_parse_date("due_date"),
        assignee_id=assignee,
        created_by=current_user.id,
    )
    db.session.add(task)
    audit("task.created", task.title, workspace_id)
    db.session.commit()
    if assignee:
        db.session.add(
            Notification(
                user_id=assignee,
                workspace_id=workspace_id,
                title="Task assigned",
                message=f"You were assigned '{task.title}'.",
                kind="task",
            )
        )
        db.session.commit()
        send_pref_email(
            assignee,
            "email_task",
            "Task assigned",
            f"You were assigned '{task.title}' in {workspace.name}.",
        )
    return redirect(url_for("platform.task_detail", task_id=task.id))


@web_bp.get("/tasks/<int:task_id>")
@login_required
def task_detail(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    require_workspace(task.workspace_id)
    labels = Label.query.filter_by(workspace_id=task.workspace_id).all()
    names = {u.id: u.name for u in User.query.all()}
    return render_template(
        "task_detail.html",
        task=task,
        labels=labels,
        comments=task.comments,
        author_names=names,
        members=User.query.join(Membership)
        .filter(Membership.workspace_id == task.workspace_id)
        .all(),
    )


@web_bp.post("/tasks/<int:task_id>/update")
@login_required
def task_update(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    require_workspace(task.workspace_id, "member")
    status = request.form.get("status", task.status)
    priority = request.form.get("priority", task.priority)
    if status not in VALID_STATUSES or priority not in VALID_PRIORITIES:
        abort(400)
    task.title = _require_text("title", 200)
    task.description = (request.form.get("description") or "").strip()[:4000]
    task.status = status
    task.priority = priority
    task.due_date = _parse_date("due_date")
    if "assignee_id" in request.form:
        assignee_id = request.form.get("assignee_id", type=int) or None
        if (
            assignee_id
            and not Membership.query.filter_by(
                workspace_id=task.workspace_id, user_id=assignee_id
            ).first()
        ):
            abort(400, description="Assignee must be a member of this workspace.")
        task.assignee_id = assignee_id
    task.updated_at = utcnow()
    audit("task.updated", task.title, task.workspace_id)
    db.session.commit()
    flash("Task updated.", "success")
    return redirect(url_for("platform.task_detail", task_id=task.id))


@web_bp.post("/tasks/<int:task_id>/delete")
@login_required
def task_delete(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    require_workspace(task.workspace_id, "admin")
    audit("task.deleted", task.title, task.workspace_id)
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("platform.tasks", workspace_id=task.workspace_id))


@web_bp.post("/tasks/<int:task_id>/move")
@login_required
def task_move(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    require_workspace(task.workspace_id, "member")
    status = request.form.get("status", "")
    if status not in VALID_STATUSES:
        abort(400)
    task.status = status
    task.updated_at = utcnow()
    audit("task.moved", f"{task.title} -> {status}", task.workspace_id)
    db.session.commit()
    return redirect(url_for("platform.board", workspace_id=task.workspace_id))


@web_bp.post("/tasks/<int:task_id>/comment")
@login_required
def task_comment(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    require_workspace(task.workspace_id)
    body = _require_text("body", 2000)
    db.session.add(TaskComment(task_id=task.id, author_id=current_user.id, body=body))
    audit("task.comment", task.title, task.workspace_id)
    db.session.commit()
    return redirect(url_for("platform.task_detail", task_id=task.id))


@web_bp.post("/tasks/<int:task_id>/labels")
@login_required
def task_label(task_id: int):
    task = db.session.get(Task, task_id) or abort(404)
    require_workspace(task.workspace_id, "member")
    label = db.session.get(Label, request.form.get("label_id", type=int)) or abort(404)
    if label.workspace_id != task.workspace_id:
        abort(403)
    if label not in task.labels:
        task.labels.append(label)
        db.session.commit()
    return redirect(url_for("platform.task_detail", task_id=task.id))


@web_bp.get("/workspaces/<int:workspace_id>/board")
@login_required
def board(workspace_id: int):
    workspace = require_workspace(workspace_id)
    tasks = Task.query.filter_by(workspace_id=workspace_id).all()
    columns = {status: [t for t in tasks if t.status == status] for status in VALID_STATUSES}
    return render_template("board.html", workspace=workspace, columns=columns)


@web_bp.get("/workspaces/<int:workspace_id>/tasks/export")
@login_required
def tasks_export(workspace_id: int):
    require_workspace(workspace_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "title", "status", "priority", "due_date", "project_id", "assignee_id"])
    for task in Task.query.filter_by(workspace_id=workspace_id).order_by(Task.id):
        writer.writerow(
            [
                task.id,
                task.title,
                task.status,
                task.priority,
                task.due_date.isoformat() if task.due_date else "",
                task.project_id,
                task.assignee_id or "",
            ]
        )
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = "attachment; filename=tasks.csv"
    return response


# ---------------------------------------------------------------------------
# Incidents
# ---------------------------------------------------------------------------
@web_bp.get("/workspaces/<int:workspace_id>/incidents")
@login_required
def incidents(workspace_id: int):
    workspace = require_workspace(workspace_id)
    items = (
        Incident.query.filter_by(workspace_id=workspace_id)
        .order_by(Incident.created_at.desc())
        .all()
    )
    resolved = [i for i in items if i.resolved_at and i.created_at]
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
    return render_template(
        "incidents.html",
        workspace=workspace,
        incidents=items,
        mttr=mttr,
        active_count=sum(1 for i in items if i.status != "resolved"),
    )


@web_bp.route("/workspaces/<int:workspace_id>/incidents/new", methods=["GET", "POST"])
@login_required
@workspace_role_required("member")
def incident_new(workspace_id: int):
    workspace = require_workspace(workspace_id, "member")
    services = Service.query.filter_by(workspace_id=workspace_id).all()
    members = User.query.join(Membership).filter(Membership.workspace_id == workspace_id).all()
    if request.method == "GET":
        return render_template(
            "incident_new.html", workspace=workspace, services=services, members=members
        )
    severity = request.form.get("severity", "SEV3")
    if severity not in VALID_SEVERITIES:
        abort(400)
    service_id = request.form.get("service_id", type=int) or None
    owner_id = request.form.get("owner_id", type=int) or None
    if service_id and not Service.query.filter_by(id=service_id, workspace_id=workspace_id).first():
        abort(400, description="Service must belong to this workspace.")
    if (
        owner_id
        and not Membership.query.filter_by(workspace_id=workspace_id, user_id=owner_id).first()
    ):
        abort(400, description="Owner must be a member of this workspace.")
    incident = Incident(
        workspace_id=workspace_id,
        service_id=service_id,
        title=_require_text("title", 200),
        description=(request.form.get("description") or "").strip()[:4000],
        severity=severity,
        owner_id=owner_id,
        created_by=current_user.id,
    )
    db.session.add(incident)
    db.session.flush()
    db.session.add(
        IncidentEvent(
            incident_id=incident.id, actor_id=current_user.id, message="Incident created."
        )
    )
    audit("incident.created", incident.title, workspace_id)
    db.session.commit()
    if owner_id:
        send_pref_email(
            owner_id,
            "email_incident",
            f"New incident: {incident.title}",
            f"Incident {incident.severity} '{incident.title}' was assigned to you "
            f"in {workspace.name}.",
        )
    return redirect(url_for("platform.incident_detail", incident_id=incident.id))


@web_bp.get("/incidents/<int:incident_id>")
@login_required
def incident_detail(incident_id: int):
    incident = db.session.get(Incident, incident_id) or abort(404)
    require_workspace(incident.workspace_id)
    return render_template(
        "incident_detail.html",
        incident=incident,
        timeline=incident.events,
        comments=incident.comments,
        author_names={u.id: u.name for u in User.query.all()},
    )


@web_bp.post("/incidents/<int:incident_id>/status")
@login_required
def incident_status(incident_id: int):
    incident = db.session.get(Incident, incident_id) or abort(404)
    require_workspace(incident.workspace_id, "member")
    status = request.form.get("status", "")
    if status not in VALID_INCIDENT_STATUSES:
        abort(400)
    incident.status = status
    if status == "resolved":
        incident.resolved_at = utcnow()
        incident.resolution_notes = (request.form.get("resolution_notes") or "").strip()[:4000]
    db.session.add(
        IncidentEvent(
            incident_id=incident.id,
            actor_id=current_user.id,
            message=f"Status changed to {status}.",
        )
    )
    audit("incident.status", f"{incident.title} -> {status}", incident.workspace_id)
    db.session.commit()
    flash("Incident updated.", "success")
    return redirect(url_for("platform.incident_detail", incident_id=incident.id))


@web_bp.post("/incidents/<int:incident_id>/comment")
@login_required
def incident_comment(incident_id: int):
    incident = db.session.get(Incident, incident_id) or abort(404)
    require_workspace(incident.workspace_id)
    db.session.add(
        IncidentComment(
            incident_id=incident.id,
            author_id=current_user.id,
            body=_require_text("body", 2000),
        )
    )
    db.session.commit()
    return redirect(url_for("platform.incident_detail", incident_id=incident.id))


@web_bp.post("/incidents/<int:incident_id>/review")
@login_required
def incident_review(incident_id: int):
    incident = db.session.get(Incident, incident_id) or abort(404)
    require_workspace(incident.workspace_id, "admin")
    notes = _require_text("resolution_notes", 4000)
    incident.resolution_notes = notes
    db.session.add(
        IncidentEvent(
            incident_id=incident.id,
            actor_id=current_user.id,
            message="Post-incident review notes recorded.",
        )
    )
    db.session.commit()
    flash("Review saved.", "success")
    return redirect(url_for("platform.incident_detail", incident_id=incident.id))


# ---------------------------------------------------------------------------
# Services and monitoring
# ---------------------------------------------------------------------------
@web_bp.get("/workspaces/<int:workspace_id>/services")
@login_required
def services(workspace_id: int):
    workspace = require_workspace(workspace_id)
    items = Service.query.filter_by(workspace_id=workspace_id).all()
    return render_template("services.html", workspace=workspace, services=items)


@web_bp.route("/workspaces/<int:workspace_id>/services/new", methods=["GET", "POST"])
@login_required
@workspace_role_required("admin")
def service_new(workspace_id: int):
    workspace = require_workspace(workspace_id, "admin")
    if request.method == "GET":
        return render_template("service_new.html", workspace=workspace)
    url = _require_text("url", 500)
    try:
        from .monitoring import validate_target

        validate_target(url)
    except UnsafeTargetError as exc:
        flash(str(exc), "error")
        return redirect(url_for("platform.service_new", workspace_id=workspace_id))
    interval = request.form.get("interval_seconds", type=int) or 60
    if interval < 30 or interval > 86400:
        abort(400)
    service = Service(
        workspace_id=workspace_id,
        name=_require_text("name", 120),
        url=url,
        interval_seconds=interval,
    )
    db.session.add(service)
    audit("service.created", service.name, workspace_id)
    db.session.commit()
    return redirect(url_for("platform.service_detail", service_id=service.id))


@web_bp.get("/services/<int:service_id>")
@login_required
def service_detail(service_id: int):
    service = db.session.get(Service, service_id) or abort(404)
    require_workspace(service.workspace_id)
    checks = (
        CheckResult.query.filter_by(service_id=service.id)
        .order_by(CheckResult.checked_at.desc())
        .limit(50)
        .all()[::-1]
    )
    return render_template("service_detail.html", service=service, checks=checks)


@web_bp.post("/services/<int:service_id>/check")
@login_required
def service_check(service_id: int):
    service = db.session.get(Service, service_id) or abort(404)
    require_workspace(service.workspace_id, "member")
    try:
        result = check_url(service.url)
    except UnsafeTargetError as exc:
        flash(str(exc), "error")
        return redirect(url_for("platform.service_detail", service_id=service.id))
    service.last_checked_at = utcnow()
    service.last_status_code = result["status_code"]
    service.last_response_ms = result["response_ms"]
    service.last_ok = result["ok"]
    db.session.add(
        CheckResult(
            service_id=service.id,
            ok=result["ok"],
            status_code=result["status_code"],
            response_ms=result["response_ms"],
            error=result["error"],
        )
    )
    audit("service.checked", service.name, service.workspace_id)
    db.session.commit()
    return redirect(url_for("platform.service_detail", service_id=service.id))


@web_bp.post("/services/<int:service_id>/toggle")
@login_required
def service_toggle(service_id: int):
    service = db.session.get(Service, service_id) or abort(404)
    require_workspace(service.workspace_id, "admin")
    service.enabled = not service.enabled
    audit("service.toggled", service.name, service.workspace_id)
    db.session.commit()
    return redirect(url_for("platform.services", workspace_id=service.workspace_id))


@web_bp.get("/workspaces/<int:workspace_id>/monitoring")
@login_required
def monitoring(workspace_id: int):
    workspace = require_workspace(workspace_id)
    services = Service.query.filter_by(workspace_id=workspace_id).all()
    checks = (
        CheckResult.query.filter(CheckResult.service_id.in_([s.id for s in services]))
        .order_by(CheckResult.checked_at.desc())
        .limit(200)
        .all()
    )
    return render_template(
        "monitoring.html",
        workspace=workspace,
        services=services,
        checks=checks,
        success_count=sum(1 for c in checks if c.ok),
    )


# ---------------------------------------------------------------------------
# Deployments, automation, reports, audit, team
# ---------------------------------------------------------------------------
@web_bp.get("/workspaces/<int:workspace_id>/deployments")
@login_required
def deployments(workspace_id: int):
    workspace = require_workspace(workspace_id)
    events = (
        DeploymentEvent.query.filter_by(workspace_id=workspace_id)
        .order_by(DeploymentEvent.received_at.desc())
        .all()
    )
    return render_template("deployments.html", workspace=workspace, events=events)


@web_bp.get("/workspaces/<int:workspace_id>/automation")
@login_required
def automation(workspace_id: int):
    workspace = require_workspace(workspace_id)
    jobs = (
        Job.query.filter_by(workspace_id=workspace_id)
        .order_by(Job.created_at.desc())
        .limit(100)
        .all()
    )
    return render_template(
        "automation.html",
        workspace=workspace,
        jobs=jobs,
        queued_count=sum(1 for j in jobs if j.status == "queued"),
        running_count=sum(1 for j in jobs if j.status == "running"),
        done_count=sum(1 for j in jobs if j.status == "done"),
        failed_count=sum(1 for j in jobs if j.status == "failed"),
    )


@web_bp.post("/jobs/<int:job_id>/retry")
@login_required
def job_retry(job_id: int):
    job = db.session.get(Job, job_id) or abort(404)
    require_workspace(job.workspace_id or -1, "admin")
    if job.status == "failed":
        job.status = "queued"
        job.attempts = 0
        job.error = None
        job.run_at = utcnow()
        db.session.commit()
        flash("Job requeued.", "success")
    return redirect(url_for("platform.automation", workspace_id=job.workspace_id))


@web_bp.post("/automation/run")
@login_required
@platform_admin_required
def automation_run():
    processed = process_once(current_app._get_current_object())
    flash(f"Processed {processed} queued jobs.", "success")
    return redirect(url_for("platform.overview"))


@web_bp.get("/workspaces/<int:workspace_id>/reports")
@login_required
def reports(workspace_id: int):
    workspace = require_workspace(workspace_id)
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
    service_ids = [s.id for s in Service.query.filter_by(workspace_id=workspace_id).all()]
    checks = CheckResult.query.filter(CheckResult.service_id.in_(service_ids)).all()
    availability = round(sum(1 for c in checks if c.ok) / len(checks) * 100, 1) if checks else None
    severity_counts = Counter(i.severity for i in incidents)
    return render_template(
        "reports.html",
        workspace=workspace,
        mttr=mttr,
        availability=availability,
        severity_counts=severity_counts,
        tasks_total=len(tasks),
        tasks_done=sum(1 for t in tasks if t.is_done),
        incidents_total=len(incidents),
        checks_total=len(checks),
    )


@web_bp.get("/workspaces/<int:workspace_id>/audit")
@login_required
def audit_log(workspace_id: int):
    minimum_role = "viewer" if current_app.config.get("PUBLIC_DEMO", False) else "admin"
    workspace = require_workspace(workspace_id, minimum_role)
    events = (
        AuditLog.query.filter_by(workspace_id=workspace_id)
        .order_by(AuditLog.created_at.desc())
        .limit(200)
        .all()
    )
    return render_template("audit.html", workspace=workspace, events=events)


@web_bp.get("/workspaces/<int:workspace_id>/team")
@login_required
def team(workspace_id: int):
    workspace = require_workspace(workspace_id)
    members = Membership.query.filter_by(workspace_id=workspace_id).all()
    users = {u.id: u for u in User.query.all()}
    return render_template(
        "team.html",
        workspace=workspace,
        members=members,
        user_names={uid: u.name for uid, u in users.items()},
        user_emails={uid: u.email for uid, u in users.items()},
    )


@web_bp.get("/notifications")
@login_required
def notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
        .all()
    )
    return render_template("notifications.html", notifications=items)


@web_bp.post("/notifications/<int:notification_id>/read")
@login_required
def notification_read(notification_id: int):
    item = db.session.get(Notification, notification_id) or abort(404)
    if item.user_id != current_user.id:
        abort(403)
    item.is_read = True
    db.session.commit()
    return redirect(url_for("platform.notifications"))


@web_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    prefs = db.session.get(NotificationPreference, current_user.id)
    if prefs is None:
        prefs = NotificationPreference(user_id=current_user.id)
        db.session.add(prefs)
        db.session.commit()
    if request.method == "POST":
        current_user.name = _require_text("name", 120)
        prefs.email_incident = bool(request.form.get("email_incident"))
        prefs.email_deployment = bool(request.form.get("email_deployment"))
        prefs.email_task = bool(request.form.get("email_task"))
        prefs.in_app = bool(request.form.get("in_app"))
        new_password = request.form.get("new_password") or ""
        if new_password:
            current_password = request.form.get("current_password") or ""
            if not verify_password(current_user.password_hash, current_password):
                flash("Current password is incorrect.", "error")
            elif len(new_password) < 10:
                flash("Password must be at least 10 characters.", "error")
            else:
                current_user.password_hash = generate_password_hash(new_password)
                message = "Password updated. Please sign in again on other devices."
                session.clear()  # invalidate all existing sessions for this user
                login_user(current_user)
                session.permanent = True
                flash(message, "success")
        audit("settings.updated", current_user.email)
        db.session.commit()
    tokens = ApiToken.query.filter_by(user_id=current_user.id).all()
    return render_template("settings.html", prefs=prefs, tokens=tokens)


@web_bp.post("/settings/tokens")
@login_required
def token_create():
    name = _require_text("name", 80)
    plain, hashed = make_api_token()
    db.session.add(ApiToken(user_id=current_user.id, name=name, token_hash=hashed))
    db.session.commit()
    flash(f"Token created (shown once): {plain}", "success")
    return redirect(url_for("platform.settings"))


@web_bp.post("/settings/tokens/<int:token_id>/delete")
@login_required
def token_delete(token_id: int):
    token = db.session.get(ApiToken, token_id) or abort(404)
    if token.user_id != current_user.id:
        abort(403)
    db.session.delete(token)
    db.session.commit()
    return redirect(url_for("platform.settings"))


@web_bp.get("/admin")
@login_required
def admin():
    require_platform_admin()
    users = User.query.order_by(User.id).all()
    workspaces = Workspace.query.order_by(Workspace.id).all()
    return render_template("admin.html", users=users, workspaces=workspaces)
