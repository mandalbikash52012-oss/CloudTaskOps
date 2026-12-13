"""Database models for the authenticated CloudTaskOps platform.

Every tenant-owned table carries ``workspace_id`` so access control can be
enforced with a single, auditable filter on every query.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .extensions import db


def utcnow() -> datetime:
    """Return naive UTC time (portable across SQLite and PostgreSQL)."""
    return datetime.now(UTC).replace(tzinfo=None)


task_labels = db.Table(
    "task_labels",
    db.Column(
        "task_id", Integer, ForeignKey("tasks_platform.id", ondelete="CASCADE"), primary_key=True
    ),
    db.Column("label_id", Integer, ForeignKey("labels.id", ondelete="CASCADE"), primary_key=True),
)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(Integer, primary_key=True)
    email = db.Column(String(255), unique=True, nullable=False, index=True)
    name = db.Column(String(120), nullable=False)
    password_hash = db.Column(String(255), nullable=False)
    role = db.Column(String(20), nullable=False, default="user")
    is_active = db.Column(Boolean, nullable=False, default=True)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)

    def get_id(self) -> str:
        return str(self.id)

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False


class Workspace(db.Model):
    __tablename__ = "workspaces"
    id = db.Column(Integer, primary_key=True)
    name = db.Column(String(120), nullable=False)
    slug = db.Column(String(120), unique=True, nullable=False, index=True)
    owner_id = db.Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class Membership(db.Model):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_membership"),)
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = db.Column(String(20), nullable=False, default="member")
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(String(160), nullable=False)
    description = db.Column(Text, default="")
    status = db.Column(String(30), nullable=False, default="active")
    created_by = db.Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class Task(db.Model):
    __tablename__ = "tasks_platform"
    __table_args__ = (
        Index("ix_tasks_workspace_status", "workspace_id", "status"),
        Index("ix_tasks_workspace_due", "workspace_id", "due_date"),
    )
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id = db.Column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(String(200), nullable=False)
    description = db.Column(Text, default="")
    status = db.Column(String(30), nullable=False, default="todo", index=True)
    priority = db.Column(String(20), nullable=False, default="medium")
    due_date = db.Column(Date, nullable=True)
    assignee_id = db.Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by = db.Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    comments = relationship("TaskComment", backref="task", cascade="all, delete-orphan")
    labels = relationship("Label", secondary=task_labels, backref="tasks")

    @property
    def is_done(self) -> bool:
        return self.status == "done"


class TaskComment(db.Model):
    __tablename__ = "task_comments"
    id = db.Column(Integer, primary_key=True)
    task_id = db.Column(
        Integer, ForeignKey("tasks_platform.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id = db.Column(Integer, ForeignKey("users.id"), nullable=False)
    body = db.Column(Text, nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class Label(db.Model):
    __tablename__ = "labels"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_label"),)
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(String(60), nullable=False)
    color = db.Column(String(20), nullable=False, default="#2563eb")


class Service(db.Model):
    __tablename__ = "services"
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(String(120), nullable=False)
    url = db.Column(String(500), nullable=False)
    interval_seconds = db.Column(Integer, nullable=False, default=60)
    enabled = db.Column(Boolean, nullable=False, default=True)
    last_checked_at = db.Column(DateTime, nullable=True)
    last_status_code = db.Column(Integer, nullable=True)
    last_response_ms = db.Column(Integer, nullable=True)
    last_ok = db.Column(Boolean, nullable=True)
    consecutive_failures = db.Column(Integer, nullable=False, default=0)
    auto_incident_id = db.Column(Integer, ForeignKey("incidents.id"), nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)

    checks = relationship("CheckResult", backref="service", cascade="all, delete-orphan")


class CheckResult(db.Model):
    __tablename__ = "check_results"
    __table_args__ = (Index("ix_checks_service_time", "service_id", "checked_at"),)
    id = db.Column(Integer, primary_key=True)
    service_id = db.Column(
        Integer, ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True
    )
    checked_at = db.Column(DateTime, nullable=False, default=utcnow, index=True)
    ok = db.Column(Boolean, nullable=False)
    status_code = db.Column(Integer, nullable=True)
    response_ms = db.Column(Integer, nullable=True)
    error = db.Column(Text, nullable=True)


class Incident(db.Model):
    __tablename__ = "incidents"
    __table_args__ = (Index("ix_incidents_workspace_status", "workspace_id", "status"),)
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_id = db.Column(Integer, ForeignKey("services.id"), nullable=True)
    title = db.Column(String(200), nullable=False)
    description = db.Column(Text, default="")
    severity = db.Column(String(20), nullable=False, default="SEV3")
    status = db.Column(String(30), nullable=False, default="open", index=True)
    owner_id = db.Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by = db.Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    resolved_at = db.Column(DateTime, nullable=True)
    resolution_notes = db.Column(Text, default="")

    events = relationship("IncidentEvent", backref="incident", cascade="all, delete-orphan")
    comments = relationship("IncidentComment", backref="incident", cascade="all, delete-orphan")


class IncidentEvent(db.Model):
    __tablename__ = "incident_events"
    id = db.Column(Integer, primary_key=True)
    incident_id = db.Column(
        Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id = db.Column(Integer, ForeignKey("users.id"), nullable=True)
    message = db.Column(Text, nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class IncidentComment(db.Model):
    __tablename__ = "incident_comments"
    id = db.Column(Integer, primary_key=True)
    incident_id = db.Column(
        Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id = db.Column(Integer, ForeignKey("users.id"), nullable=False)
    body = db.Column(Text, nullable=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(Integer, primary_key=True)
    user_id = db.Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title = db.Column(String(200), nullable=False)
    message = db.Column(Text, nullable=False)
    kind = db.Column(String(40), nullable=False, default="info")
    is_read = db.Column(Boolean, nullable=False, default=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)


class NotificationPreference(db.Model):
    __tablename__ = "notification_preferences"
    user_id = db.Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    email_incident = db.Column(Boolean, nullable=False, default=True)
    email_deployment = db.Column(Boolean, nullable=False, default=True)
    email_task = db.Column(Boolean, nullable=False, default=True)
    in_app = db.Column(Boolean, nullable=False, default=True)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    actor_id = db.Column(Integer, ForeignKey("users.id"), nullable=True)
    action = db.Column(String(80), nullable=False)
    target = db.Column(String(200), default="")
    ip_address = db.Column(String(64), nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=utcnow, index=True)


class Job(db.Model):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("dedupe_key", name="uq_job_dedupe"),)
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    kind = db.Column(String(60), nullable=False)
    payload = db.Column(JSON, nullable=False, default=dict)
    status = db.Column(String(20), nullable=False, default="queued", index=True)
    attempts = db.Column(Integer, nullable=False, default=0)
    max_attempts = db.Column(Integer, nullable=False, default=3)
    dedupe_key = db.Column(String(255), nullable=False, unique=True)
    run_at = db.Column(DateTime, nullable=False, default=utcnow, index=True)
    locked_at = db.Column(DateTime, nullable=True)
    error = db.Column(Text, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class LoginAttempt(db.Model):
    __tablename__ = "login_attempts"
    id = db.Column(Integer, primary_key=True)
    identity = db.Column(String(255), nullable=False, index=True)
    ip_address = db.Column(String(64), nullable=False)
    successful = db.Column(Boolean, nullable=False, default=False)
    created_at = db.Column(DateTime, nullable=False, default=utcnow, index=True)


class ApiToken(db.Model):
    __tablename__ = "api_tokens"
    id = db.Column(Integer, primary_key=True)
    user_id = db.Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(String(80), nullable=False)
    token_hash = db.Column(String(255), unique=True, nullable=False, index=True)
    created_at = db.Column(DateTime, nullable=False, default=utcnow)
    last_used_at = db.Column(DateTime, nullable=True)


class DeploymentEvent(db.Model):
    __tablename__ = "deployments"
    __table_args__ = (UniqueConstraint("delivery_id", name="uq_deployment_delivery"),)
    id = db.Column(Integer, primary_key=True)
    workspace_id = db.Column(
        Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    delivery_id = db.Column(String(120), nullable=False, unique=True)
    event = db.Column(String(80), nullable=False)
    repository = db.Column(String(255), default="")
    branch = db.Column(String(120), default="")
    commit_sha = db.Column(String(80), default="")
    workflow = db.Column(String(160), default="")
    conclusion = db.Column(String(40), default="")
    received_at = db.Column(DateTime, nullable=False, default=utcnow)
