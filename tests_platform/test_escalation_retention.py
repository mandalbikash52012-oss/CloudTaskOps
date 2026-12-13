"""Incident escalation and data retention jobs use real config values."""

from __future__ import annotations

from datetime import timedelta

from platform_app.extensions import db
from platform_app.jobs import HANDLERS, process_once
from platform_app.models import (
    AuditLog,
    CheckResult,
    Incident,
    IncidentEvent,
    Job,
    Service,
    utcnow,
)


def _incident(
    workspace_id: int,
    title: str,
    severity: str = "SEV3",
    status: str = "open",
    age_minutes: int = 120,
    owner_id: int | None = None,
) -> Incident:
    incident = Incident(
        workspace_id=workspace_id,
        title=title,
        severity=severity,
        status=status,
        owner_id=owner_id,
        created_by=owner_id or 1,
        created_at=utcnow() - timedelta(minutes=age_minutes),
    )
    db.session.add(incident)
    db.session.commit()
    return incident


def test_escalation_raises_severity_records_event_and_notifies(app, user_a, monkeypatch):
    emails: list[tuple] = []
    monkeypatch.setattr(
        "platform_app.jobs.send_pref_email", lambda *args: emails.append(args) or True
    )
    with app.app_context():
        stale = _incident(user_a["workspace_id"], "Stale outage", owner_id=user_a["id"])
        fresh = _incident(user_a["workspace_id"], "Fresh outage", age_minutes=5)
        top = _incident(user_a["workspace_id"], "Critical outage", severity="SEV1", age_minutes=200)
        stale_id, fresh_id, top_id = stale.id, fresh.id, top.id

    with app.app_context():
        HANDLERS["incident_escalation"]({})

    with app.app_context():
        assert db.session.get(Incident, stale_id).severity == "SEV2"
        assert db.session.get(Incident, fresh_id).severity == "SEV3"
        assert db.session.get(Incident, top_id).severity == "SEV1"
        events = IncidentEvent.query.filter_by(incident_id=stale_id).all()
        assert any("SEV3 to SEV2" in event.message for event in events)
        assert not IncidentEvent.query.filter_by(incident_id=fresh_id).all()
        assert emails and emails[0][1] == "email_incident"


def test_escalation_honours_config_minutes(app, user_a):
    app.config["ESCALATION_MINUTES"] = 240
    with app.app_context():
        incident = _incident(user_a["workspace_id"], "Two hour outage", age_minutes=120)
        incident_id = incident.id
    with app.app_context():
        HANDLERS["incident_escalation"]({})
    with app.app_context():
        assert db.session.get(Incident, incident_id).severity == "SEV3"

    app.config["ESCALATION_MINUTES"] = 60
    with app.app_context():
        HANDLERS["incident_escalation"]({})
    with app.app_context():
        assert db.session.get(Incident, incident_id).severity == "SEV2"


def test_retention_deletes_only_expired_records(app, user_a):
    with app.app_context():
        service = Service(
            workspace_id=user_a["workspace_id"],
            name="Retention service",
            url="https://example.com/health",
        )
        db.session.add(service)
        db.session.commit()
        expired = _incident(
            user_a["workspace_id"], "Old resolved", status="resolved", age_minutes=200
        )
        expired.resolved_at = utcnow() - timedelta(days=100)
        recent = _incident(
            user_a["workspace_id"], "Recent resolved", status="resolved", age_minutes=5
        )
        recent.resolved_at = utcnow()
        db.session.add(IncidentEvent(incident_id=expired.id, message="old event"))
        db.session.add(
            CheckResult(
                service_id=service.id,
                ok=False,
                checked_at=utcnow() - timedelta(days=100),
            )
        )
        db.session.add(CheckResult(service_id=service.id, ok=True, checked_at=utcnow()))
        db.session.add(
            AuditLog(
                workspace_id=user_a["workspace_id"],
                action="old.action",
                created_at=utcnow() - timedelta(days=100),
            )
        )
        db.session.add(
            AuditLog(
                workspace_id=user_a["workspace_id"],
                action="recent.action",
                created_at=utcnow(),
            )
        )
        db.session.commit()
        expired_id, recent_id = expired.id, recent.id

    with app.app_context():
        HANDLERS["retention_cleanup"]({})

    with app.app_context():
        assert db.session.get(Incident, expired_id) is None
        assert db.session.get(Incident, recent_id) is not None
        assert not IncidentEvent.query.filter_by(incident_id=expired_id).all()
        assert CheckResult.query.count() == 1
        assert CheckResult.query.one().ok is True
        assert [log.action for log in AuditLog.query.all()] == ["recent.action"]


def test_retention_can_be_disabled(app, user_a):
    app.config["RETENTION_ENABLED"] = False
    with app.app_context():
        service = Service(
            workspace_id=user_a["workspace_id"],
            name="Kept service",
            url="https://example.com/health",
        )
        db.session.add(service)
        db.session.commit()
        db.session.add(
            CheckResult(
                service_id=service.id,
                ok=True,
                checked_at=utcnow() - timedelta(days=200),
            )
        )
        db.session.commit()

    with app.app_context():
        HANDLERS["retention_cleanup"]({})
    with app.app_context():
        assert CheckResult.query.count() == 1


def test_maintenance_jobs_are_scheduled_once_per_hour(app):
    process_once(app)
    with app.app_context():
        escalation = Job.query.filter_by(kind="incident_escalation").all()
        retention = Job.query.filter_by(kind="retention_cleanup").all()
        assert len(escalation) == 1
        assert len(retention) == 1
        assert escalation[0].dedupe_key.startswith("incident-escalation:")
        assert retention[0].dedupe_key.startswith("retention-cleanup:")

    process_once(app)
    with app.app_context():
        assert Job.query.filter_by(kind="incident_escalation").count() == 1
        assert Job.query.filter_by(kind="retention_cleanup").count() == 1


def test_retention_days_comes_from_config(app, user_a):
    app.config["RETENTION_DAYS"] = 365
    with app.app_context():
        service = Service(
            workspace_id=user_a["workspace_id"],
            name="Year service",
            url="https://example.com/health",
        )
        db.session.add(service)
        db.session.commit()
        check = CheckResult(
            service_id=service.id,
            ok=True,
            checked_at=utcnow() - timedelta(days=100),
        )
        db.session.add(check)
        db.session.commit()
        check_id = check.id

    with app.app_context():
        HANDLERS["retention_cleanup"]({})
    with app.app_context():
        assert db.session.get(CheckResult, check_id) is not None
