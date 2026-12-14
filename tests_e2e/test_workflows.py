"""Focused browser workflow tests against the real running application."""

from __future__ import annotations

import re
import uuid

BASE = "http://127.0.0.1:5099"


def _register(page, email: str, name: str = "E2E User") -> None:
    page.goto(f"{BASE}/register")
    page.get_by_label("Full name").fill(name)
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password", exact=True).fill("BrowserPass123!")
    page.get_by_role("button", name="Create account").click()
    page.wait_for_url("**/login")


def _login(page, email: str, password: str = "BrowserPass123!") -> None:
    page.goto(f"{BASE}/login")
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(f"{BASE}/")


def test_invalid_credentials_and_registration_validation(page):
    page.goto(f"{BASE}/login")
    page.get_by_label("Email address").fill("nobody@example.com")
    page.get_by_label("Password", exact=True).fill("wrong-password")
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(400)
    assert "Invalid email or password" in page.content()

    page.goto(f"{BASE}/register")
    page.get_by_label("Full name").fill("Short Pass")
    page.get_by_label("Email address").fill(f"short-{uuid.uuid4().hex[:8]}@example.com")
    page.get_by_label("Password", exact=True).fill("short")
    page.get_by_role("button", name="Create account").click()
    page.wait_for_timeout(400)
    assert page.locator("#password").evaluate("el => !el.checkValidity()")


def test_logout_and_unauthorised_access(page):
    email = f"logout-{uuid.uuid4().hex[:8]}@example.com"
    _register(page, email)
    _login(page, email)
    wid = re.search(r"/workspaces/(\d+)", page.content()).group(1)
    page.locator('details.user-menu summary[aria-label="User menu"]').click()
    page.get_by_role("button", name="Sign out").click()
    page.wait_for_url("**/login")
    page.goto(f"{BASE}/workspaces/{wid}/tasks")
    page.wait_for_url("**/login*")
    assert "/login" in page.url


def test_project_task_and_incident_workflow(page):
    email = f"workflow-{uuid.uuid4().hex[:8]}@example.com"
    _register(page, email)
    _login(page, email)
    # Read the selected workspace from the workspace list.
    page.goto(f"{BASE}/workspaces")
    wid = re.search(r"/workspaces/(\d+)", page.content()).group(1)

    page.goto(f"{BASE}/workspaces/{wid}/projects/new")
    page.get_by_label("Project name").fill("Browser workflow project")
    page.get_by_role("button", name="Create project").click()
    page.wait_for_url("**/projects/*")
    pid = page.url.rstrip("/").split("/")[-1]

    page.goto(f"{BASE}/workspaces/{wid}/tasks/new")
    page.get_by_label("Title", exact=True).fill("Workflow task")
    page.locator("select[name=project_id]").select_option(pid)
    page.get_by_role("button", name="Create task").click()
    page.wait_for_url("**/tasks/*")
    tid = page.url.rstrip("/").split("/")[-1]
    page.get_by_label("Title", exact=True).fill("Workflow task edited")
    page.get_by_role("button", name="Save changes").click()
    assert "Workflow task edited" in page.content()

    page.goto(f"{BASE}/tasks/{tid}")
    page.locator("select[name=status]").first.select_option("done")
    page.get_by_role("button", name="Save changes").click()
    assert "done" in page.content().lower()

    page.goto(f"{BASE}/workspaces/{wid}/incidents/new")
    page.get_by_label("Title", exact=True).fill("Workflow incident")
    page.get_by_role("button", name="Create incident").click()
    page.wait_for_url("**/incidents/*")
    page.locator("select[name=status]").select_option("mitigated")
    page.get_by_role("button", name="Update incident").click()
    assert "mitigated" in page.content().lower()


def test_service_monitoring_and_reports_pages(page):
    email = f"monitor-{uuid.uuid4().hex[:8]}@example.com"
    _register(page, email)
    _login(page, email)
    page.goto(f"{BASE}/workspaces")
    wid = re.search(r"/workspaces/(\d+)", page.content()).group(1)

    page.goto(f"{BASE}/workspaces/{wid}/services/new")
    page.get_by_label("Service name").fill("Own public endpoint")
    page.get_by_label("HTTP(S) URL").fill("https://cloudtaskops.onrender.com/health")
    page.get_by_role("button", name="Add service").click()
    page.wait_for_url("**/services/*")
    page.get_by_role("button", name="Run check now").click()
    page.wait_for_timeout(8000)
    body = page.content()
    assert "Latest check history" in body or "No checks recorded" not in body

    for path, needle in [
        (f"/workspaces/{wid}/monitoring", "Monitoring"),
        (f"/workspaces/{wid}/reports", "MTTR"),
        (f"/workspaces/{wid}/deployments", "Deployments"),
        (f"/workspaces/{wid}/automation", "Automation"),
        (f"/workspaces/{wid}/audit", "Audit Logs"),
        (f"/workspaces/{wid}/team", "Team Members"),
        ("/notifications", "Notifications"),
        ("/settings", "Settings"),
    ]:
        response = page.goto(f"{BASE}{path}")
        assert response.status == 200, (path, response.status)
        assert needle in page.content(), path
    # Non-admin registration cannot reach the administrator inventory.
    assert page.goto(f"{BASE}/admin").status == 403


def test_navigation_theme_responsive_and_console(page):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    email = f"ui-{uuid.uuid4().hex[:8]}@example.com"
    _register(page, email)
    _login(page, email)

    page.goto(BASE)
    initial = page.evaluate("document.documentElement.dataset.theme")
    page.locator("#theme-toggle").click()
    changed = page.evaluate("document.documentElement.dataset.theme")
    assert initial != changed
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == changed

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(BASE)
    assert page.locator("#menu-toggle").is_visible()
    page.locator("#menu-toggle").click()
    assert "is-open" in (page.locator("#sidebar").get_attribute("class") or "")

    for path in ["/", "/workspaces", "/notifications", "/settings"]:
        response = page.goto(f"{BASE}{path}")
        assert response.status == 200

    assert not errors, errors
