"""Shared fixtures: a seeded store per test, a controllable clock, and MCP clients per user."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from claims_triage_mcp.config import Settings
from claims_triage_mcp.server import build_server
from claims_triage_mcp.state import AppState, build_state

ROOT = Path(__file__).resolve().parents[1]
KEYS_FILE = ROOT / "config" / "api-keys.dev.json"

DEV_KEYS = {
    "u-adj-prop": "dev-key-adjuster-property",
    "u-adj-mar": "dev-key-adjuster-marine",
    "u-sadj-all": "dev-key-senior-adjuster",
    "u-ro-prop": "dev-key-readonly-property",
    "u-agent-triage": "dev-key-triage-agent",
}


class FakeClock:
    def __init__(self, start: datetime):
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(datetime(2026, 12, 21, 10, 0, tzinfo=UTC))


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path, api_keys_file=KEYS_FILE)


@pytest.fixture
def make_state(settings: Settings, clock: FakeClock) -> Callable[..., AppState]:
    """Build an AppState on the shared test DB, acting as the given local user."""

    def factory(user: str = "u-adj-prop", **overrides: Any) -> AppState:
        return build_state(replace(settings, local_user=user, **overrides), clock=clock)

    return factory


@pytest.fixture
def client_for(make_state: Callable[..., AppState]):
    @asynccontextmanager
    async def open_client(user: str = "u-adj-prop", **overrides: Any) -> AsyncIterator[Client]:
        state = make_state(user, **overrides)
        async with Client(build_server(state)) as client:
            client.state = state  # type: ignore[attr-defined]
            yield client

    return open_client


async def call(client: Client, tool: str, args: dict[str, Any]) -> tuple[bool, dict]:
    result = await client.call_tool(tool, args)
    if result.structured_content is not None:
        return result.is_error, result.structured_content
    return result.is_error, {"text": result.content[0].text if result.content else ""}


def as_text(obj: Any) -> str:
    return json.dumps(obj, default=str)
