"""Real browser tests exercising actual application functionality."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

# Keep generated screenshots out of the repository by default. Set this env
# var when deliberately replacing the curated screenshots in docs/.
SHOTS = Path(
    os.getenv(
        "CLOUDTASKOPS_E2E_SCREENSHOTS",
        str(Path(tempfile.gettempdir()) / "cloudtaskops-e2e-screenshots"),
    )
)


def test_full_user_journey(page, server):
    SHOTS.mkdir(parents=True, exist_ok=True)
    # Registration creates a user and a personal workspace.
    page.goto(f"{server}/register")
    page.get_by_label("Full name").fill("E2E Operator")
    page.get_by_label("Email address").fill("e2e@example.com")
    page.get_by_label("Password", exact=True).fill("BrowserPass123!")
    page.get_by_role("button", name="Create account").click()
    page.wait_for_url("**/login")

    # Login redirects to the authenticated overview.
    page.get_by_label("Email address").fill("e2e@example.com")
    page.get_by_label("Password", exact=True).fill("BrowserPass123!")
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(f"{server}/")
    assert page.locator("h1, h2").count() > 0
    page.screenshot(path=str(SHOTS / "platform-overview.png"), full_page=True)

    # Workspace creation.
    page.goto(f"{server}/workspaces/new")
    page.get_by_label("Workspace name").fill("Browser Workspace")
    page.get_by_role("button", name="Create workspace").click()
    import re

    page.wait_for_url(re.compile(r"/workspaces/\d+$"))
    workspace_id = page.url.rstrip("/").split("/")[-1]
    assert workspace_id.isdigit()
    assert "Browser Workspace" in page.content()

    # Project creation.
    page.goto(f"{server}/workspaces/{workspace_id}/projects/new")
    page.get_by_label("Project name").fill("Browser Project")
    page.get_by_role("button", name="Create project").click()
    page.wait_for_url("**/projects/1")
    assert "Browser Project" in page.content()

    # Task creation and editing.
    page.goto(f"{server}/workspaces/{workspace_id}/tasks/new")
    page.get_by_label("Title", exact=True).fill("Browser task")
    page.locator("select[name=project_id]").select_option("1")
    page.get_by_role("button", name="Create task").click()
    page.wait_for_url("**/tasks/1")
    assert "Browser task" in page.content()
    page.get_by_label("Title", exact=True).fill("Browser task edited")
    page.get_by_role("button", name="Save changes").click()
    assert "Browser task edited" in page.content()

    # Kanban status transition. The board status <select> auto-submits on
    # change (see platform.js), so wait for that form submission to navigate
    # back to the board before moving on; navigating away immediately races
    # the in-flight submit and fails intermittently with ERR_ABORTED.
    page.goto(f"{server}/workspaces/{workspace_id}/board")
    page.screenshot(path=str(SHOTS / "platform-board.png"), full_page=True)
    with page.expect_navigation(url=f"**/workspaces/{workspace_id}/board"):
        page.locator("select[name=status]").first.select_option("done")
    page.goto(f"{server}/tasks/1")
    assert "Status: done" in page.content()

    # Incident management.
    page.goto(f"{server}/workspaces/{workspace_id}/incidents/new")
    page.get_by_label("Title", exact=True).fill("Browser incident")
    page.get_by_role("button", name="Create incident").click()
    page.wait_for_url("**/incidents/1")
    page.locator("select[name=status]").select_option("resolved")
    page.get_by_label("Resolution notes (used when resolved)").fill("Resolved in browser test.")
    page.get_by_role("button", name="Update incident").click()
    assert "Resolved in browser test." in page.content()
    page.screenshot(path=str(SHOTS / "platform-incident.png"), full_page=True)

    # Service configuration (DNS validation only; no third-party request).
    page.goto(f"{server}/workspaces/{workspace_id}/services/new")
    page.get_by_label("Service name").fill("Public example")
    page.get_by_label("HTTP(S) URL").fill("https://example.com/health")
    page.get_by_role("button", name="Add service").click()
    page.wait_for_url("**/services/1")
    assert "Public example" in page.content()
    page.screenshot(path=str(SHOTS / "platform-service.png"), full_page=True)

    # Reports and audit pages render genuine data.
    page.goto(f"{server}/workspaces/{workspace_id}/reports")
    assert "MTTR" in page.content()
    page.screenshot(path=str(SHOTS / "platform-reports.png"), full_page=True)
    page.goto(f"{server}/workspaces/{workspace_id}/audit")
    assert "task.created" in page.content()

    # Logout then verify unauthorised access is prevented.
    page.locator('details.user-menu summary[aria-label="User menu"]').click()
    page.get_by_role("button", name="Sign out").click()
    page.wait_for_url("**/login")
    page.goto(f"{server}/workspaces/{workspace_id}/tasks")
    page.wait_for_url("**/login*")
    assert "/login" in page.url
