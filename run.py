"""Development server entry point.

For local development only: ``python run.py``.
Production uses Gunicorn via ``wsgi.py`` (see Dockerfile and render.yaml).
"""

from __future__ import annotations

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Local development binds to loopback by default. Use HOST=0.0.0.0 only
    # when you intentionally need access from another device on your network.
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=app.config["DEBUG"],
    )
