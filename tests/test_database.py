"""Database schema, repository and persistence behaviour."""

from __future__ import annotations

import sqlite3

from app.db.database import init_db, utc_now
from app.models.task import TaskRepository


def test_schema_is_created(db_path):
    init_db(db_path, seed=False)
    connection = sqlite3.connect(db_path)
    columns = [row[1] for row in connection.execute("PRAGMA table_info(tasks)")]
    connection.close()
    assert columns == [
        "id",
        "title",
        "description",
        "completed",
        "priority",
        "due_date",
        "created_at",
        "updated_at",
    ]


def test_sample_data_is_seeded_once(db_path):
    init_db(db_path, seed=True)
    init_db(db_path, seed=True)  # simulating a second application start
    connection = sqlite3.connect(db_path)
    count = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    connection.close()
    assert count == 6


def test_utc_now_is_iso_format():
    value = utc_now()
    assert "T" in value
    assert value.endswith("+00:00")


def test_repository_crud(app):
    with app.app_context():
        repo = TaskRepository()
        created = repo.create(
            {
                "title": "Repository task",
                "description": "Direct database layer test",
                "priority": "low",
                "due_date": None,
                "completed": False,
            }
        )
        assert created.id > 0
        assert repo.get(created.id).title == "Repository task"

        updated = repo.update(created.id, {"completed": True, "priority": "high"})
        assert updated.completed is True
        assert updated.priority == "high"

        assert repo.delete(created.id) is True
        assert repo.get(created.id) is None
        assert repo.delete(created.id) is False


def test_quotes_in_title_are_stored_safely(app):
    with app.app_context():
        repo = TaskRepository()
        title = "Review O'Brien's report"
        created = repo.create({"title": title})
        assert repo.get(created.id).title == title
        assert len(repo.all(q="O'Brien")) == 1


def test_statistics_are_computed_correctly(app):
    with app.app_context():
        stats = TaskRepository().stats()
    assert stats["total"] == 6
    assert stats["completed"] == 2
    assert stats["pending"] == 4
    assert stats["high_priority_pending"] == 1
    assert stats["completion_rate"] == 33.3


def test_stats_on_empty_database(empty_app):
    with empty_app.app_context():
        stats = TaskRepository().stats()
    assert stats["total"] == 0
    assert stats["completion_rate"] == 0.0


def test_data_persists_across_connections(app, db_path):
    with app.app_context():
        created = TaskRepository().create({"title": "Persistent task"})
    connection = sqlite3.connect(db_path)
    title = connection.execute("SELECT title FROM tasks WHERE id = ?", (created.id,)).fetchone()[0]
    connection.close()
    assert title == "Persistent task"
