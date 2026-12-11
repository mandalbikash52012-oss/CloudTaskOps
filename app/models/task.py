"""Task model and repository.

The repository is the only place that builds SQL. All user-controlled values
are passed as bound parameters (``?``), which prevents SQL injection.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from ..db.database import get_db, utc_now

SORT_CLAUSES = {
    "newest": "created_at DESC, id DESC",
    "oldest": "created_at ASC, id ASC",
    "priority": "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, created_at DESC",
    "title": "title COLLATE NOCASE ASC",
    "due": "due_date IS NULL, due_date ASC, created_at DESC",
}
EDITABLE_COLUMNS = {"title", "description", "completed", "priority", "due_date"}


@dataclass(frozen=True)
class Task:
    """A single task row mapped to a Python object."""

    id: int
    title: str
    description: str
    completed: bool
    priority: str
    due_date: str | None
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: Any) -> Task:
        """Build a Task from a ``sqlite3.Row``."""
        return cls(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            completed=bool(row["completed"]),
            priority=row["priority"],
            due_date=row["due_date"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialise the task for JSON API responses."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "completed": self.completed,
            "priority": self.priority,
            "due_date": self.due_date,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class TaskRepository:
    """Data-access object for the ``tasks`` table."""

    def all(
        self,
        *,
        q: str = "",
        status: str = "all",
        priority: str = "all",
        sort: str = "newest",
    ) -> list[Task]:
        """Return tasks matching the validated filters."""
        clauses: list[str] = []
        params: list[Any] = []
        if q:
            clauses.append("(title LIKE ? OR description LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        if status == "pending":
            clauses.append("completed = 0")
        elif status == "completed":
            clauses.append("completed = 1")
        if priority != "all":
            clauses.append("priority = ?")
            params.append(priority)

        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        order = SORT_CLAUSES.get(sort, SORT_CLAUSES["newest"])
        rows = get_db().execute(f"SELECT * FROM tasks{where} ORDER BY {order}", params).fetchall()
        return [Task.from_row(row) for row in rows]

    def get(self, task_id: int) -> Task | None:
        """Return one task by id, or ``None`` when it does not exist."""
        row = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return Task.from_row(row) if row else None

    def create(self, data: dict[str, Any]) -> Task:
        """Insert a new task and return it with its generated id."""
        now = utc_now()
        values = (
            data["title"],
            data.get("description", ""),
            int(data.get("completed", False)),
            data.get("priority", "medium"),
            data.get("due_date"),
            now,
            now,
        )
        cursor = get_db().execute(
            "INSERT INTO tasks "
            "(title, description, completed, priority, due_date, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            values,
        )
        get_db().commit()
        created = self.get(cursor.lastrowid)
        assert created is not None  # noqa: S101 - insert just succeeded
        return created

    def update(self, task_id: int, data: dict[str, Any]) -> Task | None:
        """Update only the supplied, whitelisted columns."""
        columns = [key for key in data if key in EDITABLE_COLUMNS]
        if not columns:
            return self.get(task_id)
        values = [int(data[key]) if key == "completed" else data[key] for key in columns]
        values.append(utc_now())
        values.append(task_id)
        assignments = ", ".join(f"{column} = ?" for column in columns)
        get_db().execute(f"UPDATE tasks SET {assignments}, updated_at = ? WHERE id = ?", values)
        get_db().commit()
        return self.get(task_id)

    def delete(self, task_id: int) -> bool:
        """Delete a task; return True when a row was removed."""
        cursor = get_db().execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        get_db().commit()
        return cursor.rowcount > 0

    def stats(self) -> dict[str, Any]:
        """Compute dashboard statistics with a small number of SQL queries."""
        db = get_db()
        row = db.execute(
            "SELECT COUNT(*) AS total, "
            "COALESCE(SUM(completed), 0) AS completed, "
            "COALESCE(SUM(CASE WHEN priority = 'high' AND completed = 0 "
            "THEN 1 ELSE 0 END), 0) AS high_pending "
            "FROM tasks"
        ).fetchone()
        today = date.today().isoformat()
        week = (date.today() + timedelta(days=7)).isoformat()
        overdue = db.execute(
            "SELECT COUNT(*) FROM tasks "
            "WHERE completed = 0 AND due_date IS NOT NULL AND due_date < ?",
            (today,),
        ).fetchone()[0]
        due_soon = db.execute(
            "SELECT COUNT(*) FROM tasks WHERE completed = 0 AND due_date BETWEEN ? AND ?",
            (today, week),
        ).fetchone()[0]

        total = int(row["total"])
        completed = int(row["completed"])
        return {
            "total": total,
            "completed": completed,
            "pending": total - completed,
            "high_priority_pending": int(row["high_pending"]),
            "overdue": int(overdue),
            "due_soon": int(due_soon),
            "completion_rate": round(completed / total * 100, 1) if total else 0.0,
        }
