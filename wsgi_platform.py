"""WSGI entry point for Gunicorn (authenticated platform)."""

from platform_app import create_platform_app

app = create_platform_app()
