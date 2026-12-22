"""Task gates: write a test before its feature exists, and let it switch on automatically.

A test marked ``@pytest.mark.needs_task("T-017")`` is skipped while no module of the app (or
the libraries in the repo) carries ``Implements: ... T-017`` in its docstring, and runs from
the commit where the developer adds it. This keeps acceptance tests in step with the plan
without editing them when a milestone lands.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

import pytest

_IMPLEMENTS = re.compile(r"^\s*(?:\"\"\"|''')?\s*Implements:\s*([A-Za-z0-9 ,.\-]+)", re.MULTILINE)
_TASK = re.compile(r"T-\d{3}")


def implemented_tasks(*source_dirs: Path) -> set[str]:
    """Task IDs named in ``Implements:`` lines (at the start of a line) of the Python files under ``source_dirs``."""
    found: set[str] = set()
    for folder in source_dirs:
        for file in folder.rglob("*.py"):
            for match in _IMPLEMENTS.finditer(file.read_text(encoding="utf-8")):
                found.update(_TASK.findall(match.group(1)))
    return found


def source_dirs(repo: Path, use_case: str) -> list[Path]:
    """Where a use case's tasks are implemented: the app's ``src`` and every library's ``src``
    except this test-only kit."""
    libs = sorted(p for p in (repo / "libs").glob("*/src") if p.parent.name != "common-testkit")
    return [repo / "apps" / use_case / "src", *libs]


def apply_task_gates(items: Iterable[pytest.Item], implemented: set[str]) -> int:
    """Skip items whose ``needs_task`` tasks are not all implemented; returns how many were skipped."""
    skipped = 0
    for item in items:
        needed = {t for mark in item.iter_markers("needs_task") for t in mark.args}
        missing = sorted(needed - implemented)
        if missing:
            item.add_marker(pytest.mark.skip(reason=f"waits for {', '.join(missing)} (not implemented yet)"))
            skipped += 1
    return skipped
