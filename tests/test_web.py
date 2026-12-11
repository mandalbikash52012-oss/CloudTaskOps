"""Browser-facing web routes, form submissions and CSRF protection."""

from __future__ import annotations

import re

from app.services.task_service import TaskService


def _task_id(client):
    return client.get("/api/tasks").get_json()["data"][0]["id"]


def _csrf_token_from(html):
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def test_dashboard_shows_sample_tasks_and_progress(client):
    html = client.get("/").data.decode()
    assert "Review CI/CD pipeline" in html
    assert "Progress tracking" in html
    assert "Demonstration mode" in html


def test_empty_state_when_no_tasks(empty_client):
    html = empty_client.get("/").data.decode()
    assert "No tasks found" in html


def test_create_task_via_form(client):
    response = client.post(
        "/tasks",
        data={
            "title": "Created from the browser",
            "description": "Form submission test",
            "priority": "low",
            "due_date": "2026-12-25",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    html = response.data.decode()
    assert "Created from the browser" in html
    assert "Task created successfully." in html


def test_form_validation_shows_error_message(client):
    response = client.post("/tasks", data={"title": ""}, follow_redirects=True)
    html = response.data.decode()
    assert "Could not save" in html
    assert "title" in html


def test_update_task_via_form(client):
    task_id = _task_id(client)
    response = client.post(
        f"/tasks/{task_id}/update",
        data={
            "title": "Renamed from browser",
            "description": "Edited description",
            "priority": "high",
            "due_date": "2027-01-05",
            "completed": "on",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Task updated successfully." in response.data.decode()
    updated = client.get(f"/api/tasks/{task_id}").get_json()["data"]
    assert updated["title"] == "Renamed from browser"
    assert updated["completed"] is True


def test_toggle_completion_via_form(client):
    task_id = _task_id(client)
    before = client.get(f"/api/tasks/{task_id}").get_json()["data"]["completed"]
    response = client.post(f"/tasks/{task_id}/complete", follow_redirects=True)
    assert response.status_code == 200
    after = client.get(f"/api/tasks/{task_id}").get_json()["data"]["completed"]
    assert after is not before
    assert ("completed" in response.data.decode()) or ("pending" in response.data.decode())


def test_delete_task_via_form(client):
    task_id = _task_id(client)
    response = client.post(f"/tasks/{task_id}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert "Task deleted successfully." in response.data.decode()
    assert client.get(f"/api/tasks/{task_id}").status_code == 404


def test_web_form_with_invalid_task_id_returns_404(client):
    response = client.post("/tasks/999999/delete")
    assert response.status_code == 404


def test_csrf_token_is_rendered_in_forms(secured_client):
    html = secured_client.get("/").data.decode()
    assert 'name="csrf_token"' in html
    assert len(_csrf_token_from(html)) > 20


def test_csrf_missing_is_rejected(secured_client):
    response = secured_client.post("/tasks", data={"title": "No CSRF token"})
    assert response.status_code == 403
    assert "CSRF" in response.data.decode()


def test_csrf_valid_token_is_accepted(secured_client):
    token = _csrf_token_from(secured_client.get("/").data.decode())
    response = secured_client.post(
        "/tasks",
        data={
            "csrf_token": token,
            "title": "CSRF protected task",
        },
    )
    assert response.status_code == 302


def test_complete_rejects_external_referrer(client):
    """A forged Referer must not turn a form POST into an open redirect."""
    task_id = _task_id(client)
    response = client.post(
        f"/tasks/{task_id}/complete",
        headers={"Referer": "https://evil.example/phishing"},
    )
    assert response.status_code == 302
    assert "evil.example" not in response.headers["Location"]


def test_complete_allows_same_origin_referrer(client):
    task_id = _task_id(client)
    response = client.post(
        f"/tasks/{task_id}/complete",
        headers={"Referer": "http://localhost/tasks"},
    )
    assert response.status_code == 302
    assert response.headers["Location"] == "http://localhost/tasks"


def test_web_filters_are_applied(client):
    html = client.get("/?status=completed").data.decode()
    assert "Review CI/CD pipeline" not in html
    assert "Verify container health check" in html


def test_service_layer_directly(app):
    with app.app_context():
        service = TaskService()
        created = service.create_task({"title": "Service layer task", "priority": "medium"})
        assert created.id > 0
        assert service.get_task(created.id).title == "Service layer task"
        service.toggle_complete(created.id)
        assert service.get_task(created.id).completed is True
        service.delete_task(created.id)
        assert len(service.list_tasks({})) == 6
