"""Development entry point for the authenticated CloudTaskOps platform."""

from __future__ import annotations

import os

from platform_app import create_platform_app

app = create_platform_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5001")), debug=app.config["TESTING"])
