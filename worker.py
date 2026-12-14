"""Background worker process for the authenticated platform.

Processes deduplicated jobs from the database with bounded attempts and a
connection-aware retry loop. No shell commands or arbitrary code are accepted
from the user interface.
"""

from __future__ import annotations

import os
import time

from sqlalchemy.exc import SQLAlchemyError

from platform_app import create_platform_app
from platform_app.extensions import db
from platform_app.jobs import process_once

app = create_platform_app()


def wait_for_database(max_attempts: int = 60, delay: float = 2.0) -> None:
    """Wait for PostgreSQL before entering the job loop."""
    for attempt in range(1, max_attempts + 1):
        try:
            with app.app_context():
                db.session.execute(db.text("SELECT 1"))
            app.logger.info("worker_database_ready", extra={"attempt": attempt})
            return
        except SQLAlchemyError as exc:
            app.logger.warning(
                "worker_database_waiting",
                extra={"attempt": attempt, "error_type": type(exc).__name__},
            )
            time.sleep(delay)
    raise RuntimeError("Database did not become available for the worker")


def main() -> None:
    interval = int(app.config["WORKER_POLL_SECONDS"])
    wait_for_database()
    consecutive_failures = 0
    while True:
        try:
            process_once(app)
            consecutive_failures = 0
        except SQLAlchemyError as exc:
            consecutive_failures += 1
            app.logger.warning(
                "worker_database_retry",
                extra={
                    "attempt": consecutive_failures,
                    "error_type": type(exc).__name__,
                    "next_delay_seconds": min(interval * consecutive_failures, 30),
                },
            )
            time.sleep(min(interval * consecutive_failures, 30))
        except Exception:
            app.logger.exception("worker_cycle_failed")
            time.sleep(interval)


if __name__ == "__main__":
    if os.getenv("WORKER_ENABLED", "false").lower() in {"1", "true", "yes", "on"}:
        main()
    else:
        print("WORKER_ENABLED is not set; worker not started.")
