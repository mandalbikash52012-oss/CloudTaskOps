"""Database-backed background job queue and handlers.

Jobs are deduplicated by a unique key, retried with a bounded attempt count and
tracked after failure. No user interface can execute arbitrary commands.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from flask import Flask, current_app
from sqlalchemy import func

from .extensions import db
from .metrics import get_metrics
from .models import (
    AuditLog,
    CheckResult,
    Incident,
    IncidentComment,
    IncidentEvent,
    Job,
    Membership,
    Notification,
    NotificationPreference,
    Service,
    Task,
    User,
    Workspace,
    utcnow,
)
from .monitoring import check_url
from .notifications import send_pref_email

HANDLERS: dict[str, Callable[[dict[str, Any]], None]] = {}
SEVERITY_ORDER = ("SEV4", "SEV3", "SEV2", "SEV1")


def handler(name: str) -> Callable[[Callable], Callable]:
    def decorate(fn: Callable) -> Callable:
        HANDLERS[name] = fn
        return fn

    return decorate


def enqueue(
    kind: str,
    payload: dict[str, Any],
    dedupe_key: str,
    workspace_id: int | None = None,
    run_at: datetime | None = None,
) -> bool:
    """Queue a job unless the same dedupe key already exists. Returns True if queued."""
    if Job.query.filter_by(dedupe_key=dedupe_key).first() is not None:
        return False
    db.session.add(
        Job(
            kind=kind,
            payload=payload,
            workspace_id=workspace_id,
            dedupe_key=dedupe_key,
            run_at=run_at or utcnow(),
        )
    )
    db.session.commit()
    return True


def notify_users(workspace_id: int, title: str, message: str, kind: str = "info") -> None:
    members = Membership.query.filter_by(workspace_id=workspace_id).all()
    opted_out = {
        pref.user_id for pref in NotificationPreference.query.filter_by(in_app=False).all()
    }
    for member in members:
        if member.user_id in opted_out:
            continue
        db.session.add(
            Notification(
                user_id=member.user_id,
                workspace_id=workspace_id,
                title=title[:200],
                message=message,
                kind=kind,
            )
        )


@handler("service_check")
def _service_check(payload: dict[str, Any]) -> None:
    service = db.session.get(Service, int(payload["service_id"]))
    if service is None or not service.enabled:
        return
    result = check_url(service.url)
    metrics = get_metrics()
    if metrics is not None:
        metrics.record_service_check(result["ok"])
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

    if result["ok"]:
        if service.consecutive_failures >= 3 and service.auto_incident_id:
            incident = db.session.get(Incident, service.auto_incident_id)
            if incident and incident.status != "resolved":
                incident.status = "resolved"
                incident.resolved_at = utcnow()
                incident.resolution_notes = "Automatically resolved: service recovered."
                db.session.add(
                    IncidentEvent(
                        incident_id=incident.id,
                        actor_id=None,
                        message="Service recovered; incident auto-resolved.",
                    )
                )
                notify_users(
                    service.workspace_id,
                    "Service recovered",
                    f"{service.name} is healthy again.",
                    "recovery",
                )
            service.auto_incident_id = None
        service.consecutive_failures = 0
    else:
        service.consecutive_failures += 1
        if service.consecutive_failures == 3 and not service.auto_incident_id:
            incident = Incident(
                workspace_id=service.workspace_id,
                service_id=service.id,
                title=f"Auto-incident: {service.name} unavailable",
                description=f"Three consecutive failed checks. Last error: {result['error']}",
                severity="SEV2",
                status="open",
                created_by=db.session.get(Workspace, service.workspace_id).owner_id,
            )
            db.session.add(incident)
            db.session.flush()
            db.session.add(
                IncidentEvent(
                    incident_id=incident.id,
                    actor_id=None,
                    message="Incident created automatically after 3 consecutive failures.",
                )
            )
            service.auto_incident_id = incident.id
            notify_users(
                service.workspace_id,
                "Incident opened",
                f"{service.name} failed 3 consecutive health checks.",
                "incident",
            )
    db.session.commit()


@handler("task_reminder")
def _task_reminder(payload: dict[str, Any]) -> None:
    task = db.session.get(Task, int(payload["task_id"]))
    if task is None or task.is_done or task.assignee_id is None:
        return
    db.session.add(
        Notification(
            user_id=task.assignee_id,
            workspace_id=task.workspace_id,
            title="Task deadline reminder",
            message=f"'{task.title}' is due on {task.due_date}.",
            kind="reminder",
        )
    )
    db.session.commit()


@handler("deployment_failed")
def _deployment_failed(payload: dict[str, Any]) -> None:
    workspace_id = payload.get("workspace_id")
    if not workspace_id:
        return
    workspace_id = int(workspace_id)
    message = payload.get("message", "A deployment failed.")
    notify_users(workspace_id, "Deployment failure", message, "deployment")
    # Email workspace owners/admins when they opted into deployment emails.
    roles = {"owner", "admin"}
    memberships = Membership.query.filter_by(workspace_id=workspace_id).all()
    for membership in memberships:
        if membership.role not in roles:
            continue
        pref = db.session.get(NotificationPreference, membership.user_id)
        if pref is None or not pref.email_deployment:
            continue
        user = db.session.get(User, membership.user_id)
        if user:
            send_pref_email(
                membership.user_id,
                "email_deployment",
                "Deployment failure",
                message,
            )
    db.session.commit()


@handler("incident_escalation")
def _incident_escalation(payload: dict[str, Any]) -> None:
    """Raise severity one level for stale open/investigating incidents."""
    minutes = int(current_app.config.get("ESCALATION_MINUTES", 60))
    cutoff = utcnow() - timedelta(minutes=minutes)
    stale = Incident.query.filter(
        Incident.status.in_(("open", "investigating")),
        Incident.created_at <= cutoff,
    ).all()
    escalated = 0
    for incident in stale:
        rank = SEVERITY_ORDER.index(incident.severity) if incident.severity in SEVERITY_ORDER else 0
        if rank >= len(SEVERITY_ORDER) - 1:
            continue  # Already at the highest severity; nothing to escalate.
        previous = incident.severity
        incident.severity = SEVERITY_ORDER[rank + 1]
        message = (
            f"Severity escalated from {previous} to {incident.severity} automatically "
            f"(open longer than {minutes} minutes)."
        )
        db.session.add(IncidentEvent(incident_id=incident.id, actor_id=None, message=message))
        notify_users(
            incident.workspace_id,
            "Incident escalated",
            f"{incident.title}: severity raised to {incident.severity}.",
            "incident",
        )
        if incident.owner_id:
            send_pref_email(
                incident.owner_id,
                "email_incident",
                f"[ESCALATED] {incident.title}",
                message,
            )
        escalated += 1
    db.session.commit()
    current_app.logger.info("incident_escalation_completed", extra={"count": escalated})


@handler("retention_cleanup")
def _retention_cleanup(payload: dict[str, Any]) -> None:
    """Delete expired resolved incidents, check results and audit logs."""
    if not current_app.config.get("RETENTION_ENABLED", True):
        current_app.logger.info(
            "retention_cleanup_skipped", extra={"reason": "RETENTION_ENABLED is false"}
        )
        return
    days = int(current_app.config.get("RETENTION_DAYS", 90))
    cutoff = utcnow() - timedelta(days=days)
    resolved_cutoff = func.coalesce(Incident.resolved_at, Incident.created_at)
    expired_ids = [
        row[0]
        for row in db.session.query(Incident.id)
        .filter(Incident.status == "resolved", resolved_cutoff <= cutoff)
        .all()
    ]
    if expired_ids:
        db.session.query(IncidentEvent).filter(IncidentEvent.incident_id.in_(expired_ids)).delete(
            synchronize_session=False
        )
        db.session.query(IncidentComment).filter(
            IncidentComment.incident_id.in_(expired_ids)
        ).delete(synchronize_session=False)
        db.session.query(Incident).filter(Incident.id.in_(expired_ids)).delete(
            synchronize_session=False
        )
    checks = (
        db.session.query(CheckResult)
        .filter(CheckResult.checked_at <= cutoff)
        .delete(synchronize_session=False)
    )
    audits = (
        db.session.query(AuditLog)
        .filter(AuditLog.created_at <= cutoff)
        .delete(synchronize_session=False)
    )
    db.session.commit()
    current_app.logger.info(
        "retention_cleanup_completed",
        extra={"deleted": len(expired_ids) + checks + audits},
    )


def process_once(app: Flask) -> int:
    """Process due jobs once. Returns the number of jobs attempted."""
    with app.app_context():
        now = utcnow()

        # Schedule due health checks with a per-minute dedupe key.
        for service in Service.query.filter_by(enabled=True).all():
            due = (
                service.last_checked_at is None
                or service.last_checked_at + timedelta(seconds=service.interval_seconds) <= now
            )
            if due:
                bucket = now.replace(second=0, microsecond=0).isoformat()
                enqueue(
                    "service_check",
                    {"service_id": service.id},
                    f"service-check:{service.id}:{bucket}",
                    service.workspace_id,
                )

        # Maintenance runs at most once per hour thanks to the dedupe key.
        hour_bucket = now.replace(minute=0, second=0, microsecond=0).isoformat()
        enqueue("incident_escalation", {}, f"incident-escalation:{hour_bucket}")
        enqueue("retention_cleanup", {}, f"retention-cleanup:{hour_bucket}")

        jobs = (
            Job.query.filter(Job.status == "queued", Job.run_at <= now)
            .order_by(Job.run_at)
            .limit(10)
            .all()
        )
        attempted = 0
        for job in jobs:
            job.status = "running"
            job.locked_at = now
            job.attempts += 1
            db.session.commit()
            attempted += 1
            try:
                fn = HANDLERS.get(job.kind)
                if fn is None:
                    raise ValueError(f"Unknown job kind: {job.kind}")
                fn(job.payload or {})
                job.status = "done"
                job.error = None
            except Exception as exc:  # noqa: BLE001 - boundary of background work
                job.error = str(exc)[:500]
                job.status = "queued" if job.attempts < job.max_attempts else "failed"
                job.run_at = utcnow() + timedelta(minutes=job.attempts)
                if job.status == "failed":
                    metrics = get_metrics()
                    if metrics is not None:
                        metrics.record_job_failure(job.kind)
            db.session.commit()
        return attempted


def start_worker(app: Flask) -> None:
    """Start a daemon worker thread if enabled."""
    if not app.config.get("WORKER_ENABLED", False):
        return

    def loop() -> None:
        while True:
            try:
                process_once(app)
            except Exception:  # noqa: BLE001 - worker must survive transient errors
                app.logger.exception("worker_cycle_failed")
            time.sleep(app.config["WORKER_POLL_SECONDS"])

    threading.Thread(target=loop, name="cloudtaskops-worker", daemon=True).start()
