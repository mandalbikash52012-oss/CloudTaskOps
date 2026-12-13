"""Incident lifecycle and MTTR calculated from stored timestamps."""

from __future__ import annotations

from datetime import timedelta

from tests_platform.conftest import csrf, login


def create_incident(client, workspace_id):
    return client.post(
        f"/workspaces/{workspace_id}/incidents/new",
        data={"csrf_token": csrf(client), "title": "Checkout is slow", "severity": "SEV2"},
        follow_redirects=True,
    )


def test_incident_lifecycle_timeline_and_review(app, client, user_a):
    login(client, "a@example.com")
    workspace_id = user_a["workspace_id"]
    response = create_incident(client, workspace_id)
    assert response.status_code == 200
    assert b"Checkout is slow" in response.data

    for status in ("investigating", "mitigated", "resolved"):
        response = client.post(
            "/incidents/1/status",
            data={
                "csrf_token": csrf(client),
                "status": status,
                "resolution_notes": "Root cause identified and fixed.",
            },
            follow_redirects=True,
        )
        assert response.status_code == 200
    detail = client.get("/incidents/1").data.decode()
    assert "Status changed to resolved" in detail
    assert "Root cause identified and fixed." in detail

    response = client.post(
        "/incidents/1/review",
        data={"csrf_token": csrf(client), "resolution_notes": "Add regression test."},
        follow_redirects=True,
    )
    assert b"Add regression test." in response.data
    with app.app_context():
        from platform_app.models import Incident, IncidentEvent

        incident = Incident.query.first()
        assert incident.status == "resolved"
        assert incident.resolved_at is not None
        assert IncidentEvent.query.filter_by(incident_id=incident.id).count() >= 4


def test_mttr_uses_actual_resolved_records(app, client, user_a):
    login(client, "a@example.com")
    create_incident(client, user_a["workspace_id"])
    with app.app_context():
        from platform_app.extensions import db
        from platform_app.models import Incident

        incident = Incident.query.first()
        incident.resolved_at = incident.created_at + timedelta(minutes=30)
        db.session.commit()
    page = client.get(f"/workspaces/{user_a['workspace_id']}/incidents").data.decode()
    assert "30.0" in page
    api = client.get(
        "/api/v1/workspaces/1/reports", headers={"Authorization": "Bearer " + "invalid"}
    )
    assert api.status_code == 401
