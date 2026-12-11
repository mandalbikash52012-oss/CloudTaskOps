"""Development server entry point.

For local development only: ``python run.py``.
Production uses Gunicorn via ``wsgi.py`` (see Dockerfile and render.yaml).
"""

from __future__ import annotations

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=app.config["DEBUG"],
    )
