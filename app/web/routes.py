"""Server-rendered web routes.

The browser UI uses ordinary HTML forms with CSRF tokens. This keeps the app
usable without JavaScript and makes the browser attack surface small; the REST
API remains available for programmatic clients.
"""

from __future__ import annotations

from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import ValidationError
from ..services.task_service import TaskService

web_bp = Blueprint("web", __name__)
service = TaskService()


def _safe_redirect_url(candidate: str | None, fallback: str) -> str:
    """Allow only same-origin (or relative) redirect targets.

    ``Referer`` is supplied by the browser and can be influenced by a third-party
    page, so it must not be followed blindly after a state-changing form.
    """
    if not candidate:
        return fallback
    target = urlparse(candidate)
    current = urlparse(request.url)
    if target.scheme or target.netloc:
        if target.scheme != current.scheme or target.netloc != current.netloc:
            return fallback
    return candidate


def _flash_error(exc: ValidationError) -> None:
    """Turn structured validation details into one readable flash message."""
    if exc.details:
        parts = [f"{field}: {message}" for field, message in exc.details.items()]
        flash("Could not save. " + " ".join(parts), "error")
    else:
        flash(f"Could not save. {exc.message}", "error")


def _form_payload(*, include_completed: bool = False) -> dict[str, str]:
    """Copy relevant form fields into a dict, normalising the checkbox."""
    payload = {
        "title": request.form.get("title", ""),
        "description": request.form.get("description", ""),
        "priority": request.form.get("priority", "medium"),
        "due_date": request.form.get("due_date", ""),
    }
    if include_completed:
        payload["completed"] = "on" if request.form.get("completed") else ""
    return payload


@web_bp.get("/")
def dashboard():
    """Render the dashboard with statistics and all tasks."""
    filters = service.filters(request.args)
    return render_template(
        "index.html",
        tasks=service.list_tasks(request.args),
        stats=service.stats(),
        filters=filters,
        active_nav="dashboard",
    )


@web_bp.get("/tasks")
def tasks_view():
    """Render the task-management view (same template, focused navigation)."""
    filters = service.filters(request.args)
    return render_template(
        "index.html",
        tasks=service.list_tasks(request.args),
        stats=service.stats(),
        filters=filters,
        active_nav="tasks",
    )


@web_bp.get("/favicon.ico")
def favicon():
    """Avoid noisy 404 log lines for the automatic browser favicon request."""
    return "", 204


@web_bp.post("/tasks")
def create_task():
    """Handle the create-task form submission."""
    try:
        service.create_task(request.form)
        flash("Task created successfully.", "success")
    except ValidationError as exc:
        _flash_error(exc)
    return redirect(url_for("web.tasks_view"))


@web_bp.post("/tasks/<int:task_id>/update")
def update_task(task_id: int):
    """Handle the edit-task form submission."""
    try:
        service.update_task(task_id, _form_payload(include_completed=True))
        flash("Task updated successfully.", "success")
    except ValidationError as exc:
        _flash_error(exc)
    return redirect(url_for("web.tasks_view"))


@web_bp.post("/tasks/<int:task_id>/complete")
def toggle_complete(task_id: int):
    """Toggle a task's completed state."""
    try:
        task = service.toggle_complete(task_id)
        message = "Task marked as completed." if task.completed else "Task marked as pending."
        flash(message, "success")
    except ValidationError as exc:
        _flash_error(exc)
    return redirect(_safe_redirect_url(request.referrer, url_for("web.tasks_view")))


@web_bp.post("/tasks/<int:task_id>/delete")
def delete_task(task_id: int):
    """Handle the delete-task form submission (confirmed in the browser)."""
    try:
        service.delete_task(task_id)
        flash("Task deleted successfully.", "success")
    except ValidationError as exc:
        _flash_error(exc)
    return redirect(url_for("web.tasks_view"))
