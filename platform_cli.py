"""CLI utilities for the authenticated platform (no shell command execution from UI).

Uses argparse rather than Flask CLI so this tool never auto-discovers the
original read-only demo application's ``app`` module.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

from platform_app import create_platform_app
from platform_app.extensions import db
from platform_app.jobs import process_once
from platform_app.models import Incident, Membership, Project, Service, Task, User, Workspace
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
            print("Demo data already present; skipping.")
            return
        user = User(
            email="demo@cloudtaskops.local",
            name="Demo Operator",
            password_hash=hash_password("LocalDemoOnly123!"),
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
    print("Demo data created. Sign in with demo@cloudtaskops.local / LocalDemoOnly123!")


def process_jobs() -> None:
    count = process_once(app)
    print(f"Processed {count} job(s).")


def main() -> None:
    parser = argparse.ArgumentParser(description="CloudTaskOps platform utilities")
    parser.add_argument("command", choices=["init-db", "seed-demo", "process-jobs"])
    args = parser.parse_args()
    {"init-db": init_db, "seed-demo": seed_demo, "process-jobs": process_jobs}[args.command]()


if __name__ == "__main__":
    main()
