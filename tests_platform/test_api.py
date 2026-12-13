"""REST API authentication, CRUD, pagination and signed webhook tests."""

from __future__ import annotations

import hashlib
import hmac
import json

from platform_app.models import DeploymentEvent


def test_api_requires_token(client, user_a):
    assert client.get("/api/v1/workspaces").status_code == 401
    assert (
        client.get("/api/v1/workspaces", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )


def test_api_crud_and_pagination(app, client, api_token, user_a):
    headers = {"Authorization": f"Bearer {api_token}"}
    response = client.post(
        "/api/v1/workspaces/1/projects", json={"name": "API project"}, headers=headers
    )
    assert response.status_code == 201
    project_id = response.get_json()["data"]["id"]

    for index in range(25):
        response = client.post(
            "/api/v1/workspaces/1/tasks",
            json={
                "title": f"API task {index}",
                "project_id": project_id,
            },
            headers=headers,
        )
        assert response.status_code == 201

    first = client.get("/api/v1/workspaces/1/tasks?page=1&per_page=10", headers=headers).get_json()
    assert first["data"]["meta"]["total"] == 25
    assert len(first["data"]["items"]) == 10
    second = client.get("/api/v1/workspaces/1/tasks?page=3&per_page=10", headers=headers).get_json()
    assert len(second["data"]["items"]) == 5

    task_id = first["data"]["items"][0]["id"]
    response = client.patch(f"/api/v1/tasks/{task_id}", json={"status": "done"}, headers=headers)
    assert response.status_code == 200
    assert response.get_json()["data"]["status"] == "done"
    assert client.delete(f"/api/v1/tasks/{task_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/tasks/{task_id}", headers=headers).status_code == 404


def test_api_validation_errors(client, api_token):
    headers = {"Authorization": f"Bearer {api_token}"}
    assert client.post("/api/v1/workspaces/1/tasks", json={}, headers=headers).status_code == 400
    assert (
        client.post(
            "/api/v1/workspaces/1/tasks", data="x", content_type="text/plain", headers=headers
        ).status_code
        == 415
    )


def test_webhook_requires_configuration(client):
    payload = json.dumps({"repository": {"full_name": "org/repo"}})
    response = client.post(
        "/api/v1/webhooks/github",
        data=payload,
        content_type="application/json",
        headers={"X-GitHub-Delivery": "d1", "X-Hub-Signature-256": "sha256=bad"},
    )
    assert response.status_code == 503


def test_webhook_signature_and_duplicate_protection(app):
    app.config["GITHUB_WEBHOOK_SECRET"] = "test-webhook-secret"
    client = app.test_client()
    payload = json.dumps(
        {
            "repository": {"full_name": "org/repo"},
            "workflow_run": {
                "name": "CI",
                "conclusion": "failure",
                "head_branch": "main",
                "head_sha": "abc123",
            },
        }
    )
    digest = (
        "sha256=" + hmac.new(b"test-webhook-secret", payload.encode(), hashlib.sha256).hexdigest()
    )
    headers = {
        "Content-Type": "application/json",
        "X-GitHub-Event": "workflow_run",
        "X-GitHub-Delivery": "delivery-123",
        "X-Hub-Signature-256": digest,
    }
    assert client.post("/api/v1/webhooks/github", data=payload, headers=headers).status_code == 202
    assert client.post("/api/v1/webhooks/github", data=payload, headers=headers).status_code == 200
    bad_headers = dict(
        headers, **{"X-GitHub-Delivery": "delivery-124", "X-Hub-Signature-256": "sha256=bad"}
    )
    assert (
        client.post("/api/v1/webhooks/github", data=payload, headers=bad_headers).status_code == 401
    )
    with app.app_context():
        assert DeploymentEvent.query.count() == 1
