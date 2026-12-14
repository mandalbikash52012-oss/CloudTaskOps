"""Real project/task workflows through the web UI."""

from __future__ import annotations

from tests_platform.conftest import csrf, login


def _create_project(client, workspace_id, name="Project"):
    return client.post(
        f"/workspaces/{workspace_id}/projects/new",
        data={"csrf_token": csrf(client), "name": name, "description": "Test project"},
        follow_redirects=True,
    )


def _create_task(client, workspace_id, title, priority="high"):
    return client.post(
        f"/workspaces/{workspace_id}/tasks/new",
        data={
            "csrf_token": csrf(client),
            "title": title,
            "project_id": "1",
            "priority": priority,
            "status": "todo",
            "due_date": "2026-12-31",
        },
        follow_redirects=True,
    )


def test_create_edit_and_move_task(client, user_a):
    login(client, "a@example.com")
    workspace_id = user_a["workspace_id"]
    assert _create_project(client, workspace_id).status_code == 200
    response = _create_task(client, workspace_id, "Write integration test")
    assert response.status_code == 200
    assert b"Write integration test" in response.data

    response = client.post(
        "/tasks/1/update",
        data={
            "csrf_token": csrf(client),
            "title": "Renamed task",
            "description": "Updated",
            "status": "in_progress",
            "priority": "critical",
            "due_date": "2027-01-10",
        },
        follow_redirects=True,
    )
    assert b"Renamed task" in response.data

    response = client.post("/tasks/1/move", data={"csrf_token": csrf(client), "status": "done"})
    assert response.status_code == 302
    detail = client.get("/tasks/1").data.decode()
    assert "done" in detail.lower()


def test_task_comment_and_csv_export(client, user_a):
    login(client, "a@example.com")
    workspace_id = user_a["workspace_id"]
    _create_project(client, workspace_id)
    _create_task(client, workspace_id, "Exportable task")
    response = client.post(
        "/tasks/1/comment",
        data={"csrf_token": csrf(client), "body": "A real comment"},
        follow_redirects=True,
    )
    assert b"A real comment" in response.data

    csv_response = client.get(f"/workspaces/{workspace_id}/tasks/export")
    assert csv_response.status_code == 200
    assert "Exportable task" in csv_response.data.decode()
    assert csv_response.headers["Content-Type"].startswith("text/csv")


def test_task_filters_and_pagination(client, user_a):
    login(client, "a@example.com")
    workspace_id = user_a["workspace_id"]
    _create_project(client, workspace_id)
    for index in range(12):
        _create_task(client, workspace_id, f"Task {index}", "low" if index % 2 else "high")
    page1 = client.get(f"/workspaces/{workspace_id}/tasks?page=1").data.decode()
    page2 = client.get(f"/workspaces/{workspace_id}/tasks?page=2").data.decode()
    assert "Page 1 of 2" in page1
    assert "Page 2 of 2" in page2
    filtered = client.get(f"/workspaces/{workspace_id}/tasks?priority=low").data.decode()
    assert "Task 1" in filtered
    assert "Task 0" not in filtered


def test_project_progress_uses_real_data(client, user_a):
    login(client, "a@example.com")
    workspace_id = user_a["workspace_id"]
    _create_project(client, workspace_id, "Progress project")
    _create_task(client, workspace_id, "Done task")
    client.post("/tasks/1/move", data={"csrf_token": csrf(client), "status": "done"})
    detail = client.get("/projects/1").data.decode()
    assert "Progress: 100.0%" in detail
