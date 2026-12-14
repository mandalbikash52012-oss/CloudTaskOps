"""Workspace isolation and role-based access control."""

from __future__ import annotations

from tests_platform.conftest import csrf, login


def test_user_cannot_view_another_workspace(app, client, user_a, user_b):
    login(client, "b@example.com")
    assert client.get(f"/workspaces/{user_a['workspace_id']}").status_code == 403
    assert client.get(f"/workspaces/{user_a['workspace_id']}/tasks").status_code == 403


def test_viewer_cannot_create_task(app, client, user_a):
    with app.app_context():
        from platform_app.extensions import db
        from platform_app.models import Membership, Project

        membership = Membership.query.filter_by(user_id=user_a["id"]).first()
        membership.role = "viewer"
        db.session.add(
            Project(workspace_id=user_a["workspace_id"], name="P", created_by=user_a["id"])
        )
        db.session.commit()
    login(client, "a@example.com")
    response = client.post(
        f"/workspaces/{user_a['workspace_id']}/tasks/new",
        data={"csrf_token": csrf(client), "title": "Denied", "project_id": "1"},
    )
    assert response.status_code == 403


def test_api_cannot_access_other_workspace(client, api_token, user_a, user_b):
    headers = {"Authorization": f"Bearer {api_token}"}
    assert (
        client.get(
            f"/api/v1/workspaces/{user_b['workspace_id']}/tasks", headers=headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/workspaces/{user_a['workspace_id']}/tasks", headers=headers
        ).status_code
        == 200
    )


def test_platform_admin_required(app, client, user_a):
    login(client, "a@example.com")
    assert client.get("/admin").status_code == 403
    with app.app_context():
        from platform_app.extensions import db
        from platform_app.models import User

        user = db.session.get(User, user_a["id"])
        user.role = "admin"
        db.session.commit()
    assert client.get("/admin").status_code == 200


def test_task_delete_requires_admin(app, client, user_a):
    with app.app_context():
        from platform_app.extensions import db
        from platform_app.models import Membership, Project, Task

        membership = Membership.query.filter_by(user_id=user_a["id"]).first()
        membership.role = "member"
        db.session.add(
            Project(workspace_id=user_a["workspace_id"], name="P", created_by=user_a["id"])
        )
        db.session.commit()
        task = Task(
            workspace_id=user_a["workspace_id"],
            project_id=1,
            title="Protected",
            created_by=user_a["id"],
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id
    login(client, "a@example.com")
    assert (
        client.post(f"/tasks/{task_id}/delete", data={"csrf_token": csrf(client)}).status_code
        == 403
    )
