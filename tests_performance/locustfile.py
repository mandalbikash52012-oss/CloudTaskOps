"""Controlled local load test for the authenticated platform.

Run against a LOCAL server only. Never point this at the public Render service.
"""

from __future__ import annotations

import re

from locust import HttpUser, between, task


class PlatformUser(HttpUser):
    wait_time = between(0.2, 0.8)

    def on_start(self) -> None:
        html = self.client.get("/login").text
        match = re.search(r'name="csrf_token" value="([^"]+)"', html)
        csrf = match.group(1) if match else ""
        self.client.post("/login", data={
            "csrf_token": csrf,
            "email": "demo@cloudtaskops.local",
            "password": "LocalDemoOnly123!",
        })

    @task(3)
    def overview(self) -> None:
        self.client.get("/")

    @task(2)
    def tasks_page(self) -> None:
        self.client.get("/workspaces/1/tasks")

    @task(1)
    def health(self) -> None:
        self.client.get("/platform/health")

    @task(1)
    def api_status(self) -> None:
        self.client.get("/api/v1/status")
