"""Background worker process for the authenticated platform.

Processes deduplicated jobs from the database with bounded attempts. No shell
commands or arbitrary code are accepted from the user interface.
"""

from __future__ import annotations

import os
import time

from platform_app import create_platform_app
from platform_app.jobs import process_once

app = create_platform_app()


def main() -> None:
    interval = app.config["WORKER_POLL_SECONDS"]
    while True:
        try:
            process_once(app)
        except Exception:
            app.logger.exception("worker_cycle_failed")
        time.sleep(interval)


if __name__ == "__main__":
    if os.getenv("WORKER_ENABLED", "false").lower() in {"1", "true", "yes", "on"}:
        main()
    else:
        print("WORKER_ENABLED is not set; worker not started.")
