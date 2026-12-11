"""REST API blueprint.

All responses use a consistent envelope::

    {"success": true, "data": ...}
    {"success": false, "error": {"code": ..., "message": ..., "details": ...}}
"""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from ..errors import UnsupportedMediaTypeError, ValidationError
from ..services.task_service import TaskService

api_bp = Blueprint("api", __name__, url_prefix="/api")
service = TaskService()


def _json_body() -> dict:
    """Return the JSON request body or raise a structured validation error."""
    if not request.is_json:
        raise UnsupportedMediaTypeError("Request body must be sent as application/json.")
    body = request.get_json(silent=True)
    if body is None:
        raise ValidationError("Request body must contain valid JSON.")
    return body


@api_bp.get("/tasks")
def list_tasks():
    """GET /api/tasks — list, search, filter and sort tasks."""
    tasks = service.list_tasks(request.args)
    return jsonify(
        {
            "success": True,
            "data": [task.to_dict() for task in tasks],
            "count": len(tasks),
        }
    )


@api_bp.get("/tasks/<int:task_id>")
def get_task(task_id: int):
    """GET /api/tasks/<id> — retrieve one task."""
    return jsonify({"success": True, "data": service.get_task(task_id).to_dict()})


@api_bp.post("/tasks")
def create_task():
    """POST /api/tasks — create a task (HTTP 201)."""
    task = service.create_task(_json_body())
    response = jsonify(
        {"success": True, "data": task.to_dict(), "message": "Task created successfully."}
    )
    response.status_code = 201
    response.headers["Location"] = f"/api/tasks/{task.id}"
    current_app.logger.info("task_created", extra={"task_id": task.id})
    return response


@api_bp.put("/tasks/<int:task_id>")
def update_task(task_id: int):
    """PUT /api/tasks/<id> — update selected fields of a task."""
    task = service.update_task(task_id, _json_body())
    current_app.logger.info("task_updated", extra={"task_id": task_id})
    return jsonify(
        {"success": True, "data": task.to_dict(), "message": "Task updated successfully."}
    )


@api_bp.delete("/tasks/<int:task_id>")
def delete_task(task_id: int):
    """DELETE /api/tasks/<id> — remove a task."""
    service.delete_task(task_id)
    current_app.logger.info("task_deleted", extra={"task_id": task_id})
    return jsonify({"success": True, "message": "Task deleted successfully."})


@api_bp.get("/stats")
def stats():
    """GET /api/stats — dashboard statistics computed from the database."""
    return jsonify({"success": True, "data": service.stats()})
