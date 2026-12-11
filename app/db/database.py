"""SQLite database layer.

The application uses Python's built-in ``sqlite3`` module instead of an ORM.
This keeps the data layer transparent for learners and guarantees parameterised
queries (the database driver, not string concatenation, inserts user values).
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    completed   INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
    priority    TEXT    NOT NULL DEFAULT 'medium'
                        CHECK (priority IN ('low', 'medium', 'high')),
    due_date    TEXT,
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
"""

INDEXES = """
CREATE INDEX IF NOT EXISTS idx_tasks_completed ON tasks(completed);
CREATE INDEX IF NOT EXISTS idx_tasks_priority  ON tasks(priority);
CREATE INDEX IF NOT EXISTS idx_tasks_due_date  ON tasks(due_date);
"""


def utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string (seconds precision)."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def connect(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection with safe, production-friendly pragmas."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def get_db() -> sqlite3.Connection:
    """Return the request-scoped connection, creating it on first use."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    """Close the connection at the end of the request (Flask teardown hook)."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def _sample_tasks() -> list[tuple[str, str, int, str, str | None]]:
    """Return clearly-labelled demonstration rows with relative due dates."""
    today = date.today()
    return [
        (
            "Review CI/CD pipeline",
            "Demo data: check the lint, test and Docker build stages.",
            0,
            "high",
            (today + timedelta(days=1)).isoformat(),
        ),
        (
            "Update Grafana dashboard",
            "Demo data: add request latency and error-rate panels.",
            0,
            "medium",
            (today + timedelta(days=3)).isoformat(),
        ),
        (
            "Verify container health check",
            "Demo data: confirm /health returns HTTP 200 in the container.",
            1,
            "medium",
            (today - timedelta(days=1)).isoformat(),
        ),
        (
            "Document REST API examples",
            "Demo data: write curl examples for every endpoint.",
            0,
            "low",
            (today + timedelta(days=7)).isoformat(),
        ),
        (
            "Run Trivy image scan",
            "Demo data: scan the built image for known vulnerabilities.",
            1,
            "high",
            (today - timedelta(days=2)).isoformat(),
        ),
        (
            "Prepare interview demo script",
            "Demo data: practise a five-minute project walkthrough.",
            0,
            "medium",
            None,
        ),
    ]


def init_db(db_path: str, *, seed: bool = True) -> None:
    """Create the schema and optionally insert sample rows when the table is empty.

    This function is safe to call on every application start: ``CREATE TABLE
    IF NOT EXISTS`` and the count check prevent duplicate data.
    """
    connection = connect(db_path)
    try:
        connection.executescript(SCHEMA)
        connection.executescript(INDEXES)
        if seed:
            count = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
            if count == 0:
                now = utc_now()
                rows = [
                    (title, desc, done, priority, due, now, now)
                    for title, desc, done, priority, due in _sample_tasks()
                ]
                connection.executemany(
                    "INSERT INTO tasks "
                    "(title, description, completed, priority, due_date, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
        connection.commit()
    finally:
        connection.close()
