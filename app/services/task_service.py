"""Business logic layer for tasks.

Routes call the service; the service validates input and delegates persistence
to the repository. This separation keeps HTTP concerns out of data operations.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..errors import NotFoundError
from ..models.task import Task, TaskRepository
from .validation import validate_filters, validate_task_payload


class TaskService:
    """Application service coordinating validation and persistence."""

    def __init__(self, repository: TaskRepository | None = None) -> None:
        self.repository = repository or TaskRepository()

    def list_tasks(self, params: Mapping[str, Any]) -> list[Task]:
        """Return tasks matching validated query parameters."""
        return self.repository.all(**validate_filters(params))

    def filters(self, params: Mapping[str, Any]) -> dict[str, str]:
        """Return cleaned filter values for re-rendering a form."""
        return validate_filters(params)

    def get_task(self, task_id: int) -> Task:
        """Return a task or raise ``NotFoundError``."""
        task = self.repository.get(task_id)
        if task is None:
            raise NotFoundError(f"Task {task_id} was not found.")
        return task

    def create_task(self, payload: Any) -> Task:
        """Validate and create a task."""
        return self.repository.create(validate_task_payload(payload))

    def update_task(self, task_id: int, payload: Any) -> Task:
        """Validate and update a task, raising ``NotFoundError`` if absent."""
        self.get_task(task_id)  # existence check gives a consistent 404
        cleaned = validate_task_payload(payload, partial=True)
        return self.repository.update(task_id, cleaned) or self.get_task(task_id)

    def toggle_complete(self, task_id: int) -> Task:
        """Flip the completed flag of a task."""
        task = self.get_task(task_id)
        updated = self.repository.update(task_id, {"completed": not task.completed})
        assert updated is not None  # noqa: S101 - existence already checked
        return updated

    def delete_task(self, task_id: int) -> None:
        """Delete a task, raising ``NotFoundError`` if it does not exist."""
        if not self.repository.delete(task_id):
            raise NotFoundError(f"Task {task_id} was not found.")

    def stats(self) -> dict[str, Any]:
        """Return dashboard statistics."""
        return self.repository.stats()
