"""Upstream call timeouts (NFR-009).

Reads run in a worker thread and are abandoned after the timeout. Writes are not abandoned:
each runs in one SQLite transaction, bounded by the connection's own 5 s lock timeout, so a
write either commits fully or not at all.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from functools import partial
from typing import TypeVar

import anyio

from claims_triage_mcp.errors import ToolFailure

T = TypeVar("T")


def _unavailable() -> ToolFailure:
    return ToolFailure(
        "upstream_unavailable",
        "A claims system did not respond in time.",
        "Retry in a few seconds. No change was made.",
    )


async def run_read(timeout_s: float, fn: Callable[..., T], *args: object) -> T:
    try:
        with anyio.fail_after(timeout_s):
            return await anyio.to_thread.run_sync(partial(fn, *args), abandon_on_cancel=True)
    except TimeoutError as exc:
        raise _unavailable() from exc
    except sqlite3.OperationalError as exc:
        raise _unavailable() from exc


async def run_write(fn: Callable[..., T], *args: object) -> T:
    try:
        return await anyio.to_thread.run_sync(partial(fn, *args))
    except sqlite3.OperationalError as exc:
        raise _unavailable() from exc
