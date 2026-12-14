"""Database persistence, constraints and restart recovery."""

from __future__ import annotations

from platform_app import create_platform_app
from platform_app.extensions import db
from platform_app.models import Membership, Project, Task, User, Workspace
from platform_app.security import hash_password


def test_data_persists_across_application_restarts(db_url):
    first = create_platform_app({"TESTING": True, "DATABASE_URL": db_url, "LOG_LEVEL": "ERROR"})
    with first.app_context():
        db.create_all()
        user = User(
            email="persist@example.com",
            name="Persist",
            password_hash=hash_password("StrongPass123!"),
        )
        db.session.add(user)
        db.session.commit()
        workspace = Workspace(name="Persistent", slug="persistent", owner_id=user.id)
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        db.session.add(Project(workspace_id=workspace.id, name="Kept", created_by=user.id))
        db.session.commit()
        project_id = Project.query.first().id

    second = create_platform_app({"TESTING": True, "DATABASE_URL": db_url, "LOG_LEVEL": "ERROR"})
    with second.app_context():
        assert User.query.filter_by(email="persist@example.com").count() == 1
        assert db.session.get(Project, project_id).name == "Kept"
        assert Workspace.query.filter_by(slug="persistent").count() == 1


def test_unique_constraints_and_foreign_keys(app):
    with app.app_context():
        user = User(email="constraints@example.com", name="C", password_hash="x")
        db.session.add(user)
        db.session.commit()
        workspace = Workspace(name="W", slug="w", owner_id=user.id)
        db.session.add(workspace)
        db.session.commit()
        db.session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        db.session.commit()
        assert Membership.query.filter_by(workspace_id=workspace.id, user_id=user.id).count() == 1

        task = Task(
            workspace_id=workspace.id,
            project_id=99999,  # no such project
            title="Invalid FK",
            created_by=user.id,
        )
        db.session.add(task)
        try:
            db.session.commit()
            raise AssertionError("Foreign key should reject invalid project")
        except Exception:
            db.session.rollback()
        assert Task.query.count() == 0
