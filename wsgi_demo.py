"""WSGI entry point for the zero-cost public read-only v2 showcase.

Run the seed command before starting Gunicorn (see render.demo.yaml)::

    python platform_cli.py seed-public-demo
    gunicorn wsgi_demo:app --bind 0.0.0.0:$PORT --workers 1 --threads 4

The public demo never connects to PostgreSQL, has no worker, no registration,
no administrative routes and no arbitrary monitoring targets. All mutations
are rejected by a server-side guard in the application factory.
"""

import os

from platform_app import create_platform_app

app = create_platform_app(
    {
        "PUBLIC_DEMO": True,
        "REGISTRATION_ENABLED": False,
        "DATABASE_URL": os.getenv(
            "DATABASE_URL",
            os.getenv("PUBLIC_DEMO_DATABASE_URL", "sqlite:///instance/public-demo.db"),
        ),
        "SESSION_COOKIE_SECURE": True,
        "WORKER_ENABLED": False,
    }
)
