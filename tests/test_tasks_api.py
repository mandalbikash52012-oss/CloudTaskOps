"""REST API behaviour: CRUD, filters, statistics and error responses."""

from __future__ import annotations


def _first_task(client):
    return client.get("/api/tasks").get_json()["data"][0]


def test_list_tasks_returns_sample_data(client):
    response = client.get("/api/tasks")
    body = response.get_json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["count"] == 6
    assert len(body["data"]) == 6
    assert set(body["data"][0]) >= {"id", "title", "completed", "priority", "due_date"}


def test_get_task_by_id(client):
    task = _first_task(client)
    response = client.get(f"/api/tasks/{task['id']}")
    assert response.status_code == 200
    assert response.get_json()["data"]["id"] == task["id"]


def test_get_missing_task_returns_404(client):
    response = client.get("/api/tasks/999999")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


def test_create_task_returns_201_and_location(client):
    response = client.post(
        "/api/tasks",
        json={
            "title": "Write API tests",
            "description": "Cover every endpoint.",
            "priority": "high",
            "due_date": "2026-12-31",
        },
    )
    assert response.status_code == 201
    body = response.get_json()
    assert body["success"] is True
    created = body["data"]
    assert created["title"] == "Write API tests"
    assert created["completed"] is False
    assert response.headers["Location"] == f"/api/tasks/{created['id']}"
    assert client.get(f"/api/tasks/{created['id']}").status_code == 200


def test_create_task_with_missing_title_returns_validation_error(client):
    response = client.post("/api/tasks", json={"description": "No title here."})
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"]["code"] == "validation_error"
    assert "title" in body["error"]["details"]


def test_create_task_with_blank_title_returns_validation_error(client):
    response = client.post("/api/tasks", json={"title": "   "})
    assert response.status_code == 400
    assert "title" in response.get_json()["error"]["details"]


def test_create_task_with_invalid_priority_returns_validation_error(client):
    response = client.post("/api/tasks", json={"title": "Valid title", "priority": "urgent"})
    assert response.status_code == 400
    assert "priority" in response.get_json()["error"]["details"]


def test_create_task_with_invalid_date_returns_validation_error(client):
    response = client.post("/api/tasks", json={"title": "Valid title", "due_date": "31-12-2026"})
    assert response.status_code == 400
    assert "due_date" in response.get_json()["error"]["details"]


def test_create_task_with_impossible_date_returns_validation_error(client):
    response = client.post("/api/tasks", json={"title": "Valid title", "due_date": "2026-02-30"})
    assert response.status_code == 400
    assert "due_date" in response.get_json()["error"]["details"]


def test_create_task_without_json_returns_415(client):
    response = client.post("/api/tasks", data="title=hello", content_type="text/plain")
    assert response.status_code == 415
    assert response.get_json()["error"]["code"] == "unsupported_media_type"


def test_create_task_with_malformed_json_returns_400(client):
    response = client.post("/api/tasks", data="{not-json", content_type="application/json")
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_update_task_partially(client):
    task = _first_task(client)
    response = client.put(f"/api/tasks/{task['id']}", json={"description": "Updated description."})
    assert response.status_code == 200
    updated = response.get_json()["data"]
    assert updated["description"] == "Updated description."
    assert updated["title"] == task["title"]  # omitted fields are preserved


def test_update_task_completion(client):
    task = _first_task(client)
    response = client.put(f"/api/tasks/{task['id']}", json={"completed": True})
    assert response.status_code == 200
    assert response.get_json()["data"]["completed"] is True


def test_update_missing_task_returns_404(client):
    response = client.put("/api/tasks/999999", json={"title": "Nope"})
    assert response.status_code == 404


def test_delete_task(client):
    created = client.post("/api/tasks", json={"title": "Delete me"}).get_json()["data"]
    task_id = created["id"]
    assert client.delete(f"/api/tasks/{task_id}").status_code == 200
    assert client.get(f"/api/tasks/{task_id}").status_code == 404


def test_delete_missing_task_returns_404(client):
    assert client.delete("/api/tasks/999999").status_code == 404


def test_stats_endpoint_matches_database(client):
    response = client.get("/api/stats")
    assert response.status_code == 200
    stats = response.get_json()["data"]
    assert stats["total"] == 6
    assert stats["pending"] == stats["total"] - stats["completed"]
    assert 0 <= stats["completion_rate"] <= 100
    assert "overdue" in stats and "due_soon" in stats


def test_search_filter_and_sort(client):
    response = client.get("/api/tasks?q=grafana")
    body = response.get_json()
    assert response.status_code == 200
    assert body["count"] == 1
    assert "Grafana" in body["data"][0]["title"]

    completed = client.get("/api/tasks?status=completed").get_json()["data"]
    assert completed and all(task["completed"] for task in completed)

    high = client.get("/api/tasks?priority=high").get_json()["data"]
    assert high and all(task["priority"] == "high" for task in high)

    titles = [t["title"] for t in client.get("/api/tasks?sort=title").get_json()["data"]]
    assert titles == sorted(titles, key=str.lower)


def test_invalid_filter_returns_400(client):
    response = client.get("/api/tasks?status=unknown")
    assert response.status_code == 400
    assert "status" in response.get_json()["error"]["details"]


def test_sql_injection_attempt_is_harmless(client):
    response = client.get("/api/tasks?q=' OR 1=1 --")
    assert response.status_code == 200
    assert response.get_json()["count"] == 0


def test_xss_payload_is_not_executed_in_html(client):
    payload = '<script>alert("xss")</script>'
    created = client.post("/api/tasks", json={"title": payload}).get_json()["data"]
    assert created["title"] == payload  # stored verbatim in the API
    html = client.get("/").data.decode()
    assert "<script>alert" not in html  # Jinja autoescapes it in the browser UI
