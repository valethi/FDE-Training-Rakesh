"""Locust load profile. One tagged task per scenario named in thresholds.yaml."""

from __future__ import annotations

from locust import HttpUser, between, tag, task


class ServiceUser(HttpUser):
    wait_time = between(0.5, 2.0)

    @tag("health")
    @task
    def health(self) -> None:
        self.client.get("/health", name="health")
