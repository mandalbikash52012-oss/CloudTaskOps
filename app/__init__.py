"""CloudTaskOps application factory.

Import :func:`create_app` to build a configured Flask application instance.
The factory keeps test, local and production configurations isolated.
"""

from __future__ import annotations

from typing import Any

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .api.routes import api_bp
from .config import load_config, to_flask_config
from .db.database import close_db, init_db
from .errors import register_error_handlers
from .health import system_bp
from .logging_config import configure_logging
from .middleware import get_csrf_token, register_middleware
from .web.routes import web_bp

__version__ = "1.0.0"


def create_app(overrides: dict[str, Any] | None = None) -> Flask:
    """Create and configure a Flask application.

    Args:
        overrides: Optional config values used by tests, e.g.
            ``{"TESTING": True, "CSRF_ENABLED": False, "DATABASE_PATH": "/tmp/x.db"}``.
    """
    config = load_config(overrides)
    app = Flask(__name__)
    app.config.update(to_flask_config(config))
    app.config.setdefault("PROPAGATE_EXCEPTIONS", False)

    # Render correctly behind Render's HTTPS reverse proxy.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    configure_logging(app)
    register_error_handlers(app)
    register_middleware(app)

    init_db(app.config["DATABASE_PATH"], seed=app.config["SEED_DEMO_DATA"])
    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(system_bp)
    app.teardown_appcontext(close_db)

    @app.context_processor
    def _inject_template_context() -> dict[str, object]:
        """Make the CSRF token and demo-mode flag available to templates."""
        return {
            "csrf_token": get_csrf_token(),
            "read_only": bool(config.DEMO_MODE),
        }

    if config.SECRET_KEY.startswith("dev-only") and not (config.DEBUG or config.TESTING):
        app.logger.warning(
            "insecure_default_secret_key",
            extra={"hint": "Set the SECRET_KEY environment variable before deployment."},
        )
    app.logger.info(
        "application_initialized",
        extra={
            "version": __version__,
            "demo_mode": config.DEMO_MODE,
            "csrf_enabled": config.CSRF_ENABLED,
            "api_key_required": bool(config.API_KEY),
        },
    )
    return app
