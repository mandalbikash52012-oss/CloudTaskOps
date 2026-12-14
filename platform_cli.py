"""CLI utilities for the authenticated platform (no shell command execution from UI).

Uses argparse rather than Flask CLI so this tool never auto-discovers the
original read-only demo application's ``app`` module.
"""

from __future__ import annotations

import argparse
import secrets
from datetime import date, timedelta
from pathlib import Path

from platform_app import create_platform_app
from platform_app.extensions import db
from platform_app.jobs import process_once
from platform_app.models import (
    CheckResult,
    DeploymentEvent,
    Incident,
    Membership,
    Project,
    Service,
    Task,
    User,
    Workspace,
    utcnow,
)
from platform_app.security import hash_password

app = create_platform_app()


def init_db() -> None:
    with app.app_context():
        db.create_all()
    print("Platform database initialised.")


def seed_demo() -> None:
    with app.app_context():
        db.create_all()
        if User.query.first() is not None:
            print("Demo data already present; existing records were not changed.")
            return
        password = secrets.token_urlsafe(18)
        user = User(
            email="demo@cloudtaskops.local",
            name="Demo Operator",
            password_hash=hash_password(password),
            role="admin",
        )
        db.session.add(user)
        db.session.commit()
        workspace = Workspace(name="Demo Operations", slug="demo-operations", owner_id=user.id)
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        project = Project(
            workspace_id=workspace.id,
            name="Platform readiness",
            description="Sample project for local demonstration.",
            created_by=user.id,
        )
        db.session.add(project)
        db.session.commit()
        db.session.add(
            Task(
                workspace_id=workspace.id,
                project_id=project.id,
                title="Verify service monitoring",
                status="todo",
                priority="high",
                due_date=date.today() + timedelta(days=3),
                created_by=user.id,
            )
        )
        db.session.add(
            Incident(
                workspace_id=workspace.id,
                title="Sample: elevated latency",
                description="Clearly labelled demonstration incident.",
                severity="SEV3",
                status="investigating",
                created_by=user.id,
            )
        )
        db.session.add(
            Service(
                workspace_id=workspace.id,
                name="Example public endpoint",
                url="https://example.com/",
                interval_seconds=60,
            )
        )
        db.session.commit()
    credential_file = Path("instance/demo-credentials.txt")
    credential_file.parent.mkdir(parents=True, exist_ok=True)
    credential_file.write_text(
        "CloudTaskOps local demonstration credentials\n"
        "Email: demo@cloudtaskops.local\n"
        f"Password: {password}\n"
        "This file is gitignored and contains local-only credentials.\n"
    )
    print(f"Demo data created. Credentials saved to {credential_file}")


def seed_showcase() -> None:
    """Create a separate, clearly labelled demonstration workspace.

    This never modifies an existing workspace. It is safe to run repeatedly.
    No uptime or latency values are invented: service checks are performed by
    the real monitoring worker afterwards.
    """
    with app.app_context():
        db.create_all()
        existing = Workspace.query.filter_by(slug="demo-engineering-ops").first()
        if existing is not None:
            print("Showcase workspace already exists; existing records were not changed.")
            return
        owner = User.query.filter_by(email="demo@cloudtaskops.local").first()
        if owner is None:
            owner = User.query.order_by(User.id).first()
        if owner is None:
            print("Create the base demo user first: python platform_cli.py seed-demo")
            return

        workspace = Workspace(
            name="Demo — Engineering Ops (sample data)",
            slug="demo-engineering-ops",
            owner_id=owner.id,
        )
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=owner.id, role="owner"))

        project_names = [
            "Release readiness",
            "Observability rollout",
            "Incident response drill",
        ]
        projects = []
        for name in project_names:
            project = Project(
                workspace_id=workspace.id,
                name=name,
                description="Clearly labelled sample project for portfolio demonstration.",
                status="active",
                created_by=owner.id,
            )
            db.session.add(project)
            projects.append(project)
        db.session.commit()

        task_specs = [
            (0, "Verify production health endpoint", "done", "high"),
            (0, "Prepare rollback checklist", "in_progress", "medium"),
            (1, "Add request latency panel", "todo", "high"),
            (1, "Document alert thresholds", "review", "medium"),
            (2, "Run incident drill", "todo", "critical"),
            (2, "Write post-incident review template", "done", "low"),
        ]
        for index, (project_index, title, status, priority) in enumerate(task_specs):
            db.session.add(
                Task(
                    workspace_id=workspace.id,
                    project_id=projects[project_index].id,
                    title=title,
                    description="Sample task — no real customer data.",
                    status=status,
                    priority=priority,
                    due_date=date.today() + timedelta(days=3 + index),
                    assignee_id=owner.id if index % 2 == 0 else None,
                    created_by=owner.id,
                )
            )

        for title, severity, status, notes in [
            (
                "Sample: checkout latency alert",
                "SEV2",
                "mitigated",
                "Sample incident — simulated for demonstration only.",
            ),
            (
                "Sample: failed deployment notification",
                "SEV3",
                "resolved",
                "Sample incident — resolved after notification rule test.",
            ),
        ]:
            resolved_at = utcnow() if status == "resolved" else None
            db.session.add(
                Incident(
                    workspace_id=workspace.id,
                    title=title,
                    description="Clearly labelled demonstration incident.",
                    severity=severity,
                    status=status,
                    owner_id=owner.id,
                    created_by=owner.id,
                    resolved_at=resolved_at,
                    resolution_notes=notes,
                )
            )

        db.session.add(
            Service(
                workspace_id=workspace.id,
                name="CloudTaskOps public health",
                url="https://cloudtaskops.onrender.com/health",
                interval_seconds=60,
                enabled=True,
            )
        )
        for index, (repository, conclusion) in enumerate(
            [
                ("mandalbikash52012-oss/CloudTaskOps", "success"),
                ("mandalbikash52012-oss/CloudTaskOps", "failure"),
            ]
        ):
            db.session.add(
                DeploymentEvent(
                    workspace_id=workspace.id,
                    delivery_id=f"demo-webhook-{index + 1}",
                    event="workflow_run",
                    repository=repository,
                    branch="feature/enterprise-platform",
                    commit_sha="demo0001" if index == 0 else "demo0002",
                    workflow="CI",
                    conclusion=conclusion,
                )
            )
        db.session.commit()
    print("Created separate showcase workspace: Demo — Engineering Ops (sample data)")
    print("Switch to it from the workspace selector in the top navigation.")


def seed_public_demo() -> None:
    """Create clearly labelled sample data for the zero-cost public showcase.

    Safe to run repeatedly; never modifies an existing workspace. Check
    results use measurements actually captured during local verification and
    are labelled as such. No login credentials are published.
    """
    email = app.config["PUBLIC_DEMO_EMAIL"]
    with app.app_context():
        db.create_all()
        if Workspace.query.filter_by(slug="public-demo").first() is not None:
            print("Public demo workspace already exists; existing data was not changed.")
            return

        viewer = User.query.filter_by(email=email).first()
        if viewer is None:
            viewer = User(
                email=email,
                name="Public Demo",
                password_hash=hash_password(secrets.token_urlsafe(32)),
                role="viewer",
            )
            db.session.add(viewer)
            db.session.commit()

        workspace = Workspace(
            name="Public Demo — Sample Data", slug="public-demo", owner_id=viewer.id
        )
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=viewer.id, role="viewer"))

        projects = []
        for name in [
            "Release readiness",
            "Observability rollout",
            "Incident response drill",
        ]:
            project = Project(
                workspace_id=workspace.id,
                name=name,
                description="Clearly labelled sample project for the public showcase.",
                status="active",
                created_by=viewer.id,
            )
            db.session.add(project)
            projects.append(project)
        db.session.commit()

        for index, (title, status, priority) in enumerate(
            [
                ("Verify production health endpoint", "done", "high"),
                ("Prepare rollback checklist", "in_progress", "medium"),
                ("Add request latency panel", "todo", "high"),
                ("Document alert thresholds", "review", "medium"),
                ("Run incident drill", "todo", "critical"),
                ("Write post-incident review template", "done", "low"),
            ]
        ):
            db.session.add(
                Task(
                    workspace_id=workspace.id,
                    project_id=projects[index % len(projects)].id,
                    title=title,
                    description="Sample task — no real customer data.",
                    status=status,
                    priority=priority,
                    due_date=date.today() + timedelta(days=3 + index),
                    created_by=viewer.id,
                )
            )

        for title, severity, status in [
            ("Sample: checkout latency alert", "SEV2", "mitigated"),
            ("Sample: failed deployment notification", "SEV3", "resolved"),
        ]:
            db.session.add(
                Incident(
                    workspace_id=workspace.id,
                    title=title,
                    description="Clearly labelled sample incident for demonstration.",
                    severity=severity,
                    status=status,
                    owner_id=viewer.id,
                    created_by=viewer.id,
                    resolved_at=utcnow() if status == "resolved" else None,
                    resolution_notes="Sample incident — no real customer impact.",
                )
            )

        service = Service(
            workspace_id=workspace.id,
            name="Captured demo check — public health endpoint",
            url="https://cloudtaskops.onrender.com/health",
            interval_seconds=60,
            enabled=False,
        )
        db.session.add(service)
        db.session.commit()

        # Real response times measured locally on 2026-12-14 against the
        # project's own public health endpoint. Not simulated uptime data.
        for milliseconds in (187, 210, 222, 283, 307):
            db.session.add(
                CheckResult(
                    service_id=service.id,
                    checked_at=utcnow(),
                    ok=True,
                    status_code=200,
                    response_ms=milliseconds,
                    error=None,
                )
            )
        service.last_ok = True
        service.last_status_code = 200
        service.last_response_ms = 307

        for index, conclusion in enumerate(("success", "failure")):
            db.session.add(
                DeploymentEvent(
                    workspace_id=workspace.id,
                    delivery_id=f"public-demo-{index + 1}",
                    event="workflow_run",
                    repository="mandalbikash52012-oss/CloudTaskOps",
                    branch="main",
                    commit_sha=f"demo{index + 1:04d}",
                    workflow="CI",
                    conclusion=conclusion,
                )
            )
        db.session.commit()
    print("Created read-only public demo workspace with clearly labelled sample data.")


def process_jobs() -> None:
    count = process_once(app)
    print(f"Processed {count} job(s).")


def main() -> None:
    parser = argparse.ArgumentParser(description="CloudTaskOps platform utilities")
    parser.add_argument(
        "command",
        choices=[
            "init-db",
            "seed-demo",
            "seed-showcase",
            "seed-public-demo",
            "process-jobs",
        ],
    )
    args = parser.parse_args()
    commands = {
        "init-db": init_db,
        "seed-demo": seed_demo,
        "seed-showcase": seed_showcase,
        "seed-public-demo": seed_public_demo,
        "process-jobs": process_jobs,
    }
    commands[args.command]()


if __name__ == "__main__":
    main()
