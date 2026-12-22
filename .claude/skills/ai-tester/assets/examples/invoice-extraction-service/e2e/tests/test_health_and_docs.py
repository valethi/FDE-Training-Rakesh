"""Smoke checks run after every deployment (plan section 11: "/health, one extraction")."""

from __future__ import annotations

import pytest


@pytest.mark.needs_task("T-034")
@pytest.mark.covers("getHealth", "FR-API-04", "NFR-14")
def test_health_reports_model_and_prompt_version(api):
    response = api.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"].startswith("claude-")
    assert body["prompt_version"].count(".") == 2


@pytest.mark.needs_task("T-034")
@pytest.mark.covers("FR-API-05")
def test_openapi_docs_are_published(api):
    assert api.get("/docs").status_code == 200
    assert api.get("/openapi.json").json()["info"]["title"]
