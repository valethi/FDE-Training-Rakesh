"""End-to-end fixtures: black-box access to a running environment.

``BASE_URL`` (required) and credentials come only from the environment; nothing here imports
the app. Locally a missing target skips; CI sets ``QE_REQUIRE_TARGET=1`` so it fails instead.
"""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest

from common_testkit import base_url, require_env


@pytest.fixture(scope="session")
def target() -> str:
    return base_url()


@pytest.fixture
def api(target: str) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=target, timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        yield client


@pytest.fixture
def api_key() -> str:
    return require_env("E2E_API_KEY")
