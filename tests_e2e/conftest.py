"""Browser end-to-end fixtures: a real server and a real Chromium browser."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:5099"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    """Start the authenticated platform on a local port with an isolated DB."""
    database = tmp_path_factory.mktemp("e2e") / "platform.db"
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": os.environ.get("E2E_DATABASE_URL") or f"sqlite:///{database}",
            "PLATFORM_SECRET_KEY": "e2e-only-secret-key",
            "PORT": "5099",
            "LOG_LEVEL": "ERROR",
        }
    )
    subprocess.run(
        [sys.executable, "platform_cli.py", "init-db"],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
    )
    process = subprocess.Popen(
        [sys.executable, "serve_platform.py"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    import urllib.request

    ready = False
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"{BASE}/platform/health", timeout=2) as response:
                if response.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.5)
    if not ready:
        process.terminate()
        raise RuntimeError("Platform server did not become ready for E2E tests")
    yield BASE
    process.terminate()
    process.wait(timeout=10)


@pytest.fixture
def page(server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1400, "height": 1000})
        browser_page = context.new_page()
        yield browser_page
        context.close()
        browser.close()
