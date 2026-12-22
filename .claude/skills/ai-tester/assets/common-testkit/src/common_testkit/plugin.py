"""pytest plugin (entry point ``pytest11``): applies ``needs_task`` gates to every qe/ suite.

For a test under ``qe/<suite>/<use-case>/``, the use case comes from the path, and the gate
uses that app's ``Implements:`` markers. Tests elsewhere (apps, libs) are left alone, so the
plugin is safe to load in the whole workspace and suites need no conftest boilerplate.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from common_testkit.repo import repo_root
from common_testkit.tasks import apply_task_gates, implemented_tasks, source_dirs


def use_case_of(path: Path) -> tuple[Path, str] | None:
    """(repo root, use case) for a path inside ``qe/<suite>/<use-case>/``, else None."""
    parts = path.resolve().parts
    for i in range(len(parts) - 3, -1, -1):
        if parts[i] == "qe":
            return Path(*parts[:i]), parts[i + 2]
    return None


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    cache: dict[tuple[Path, str], set[str]] = {}
    by_use_case: dict[tuple[Path, str], list[pytest.Item]] = {}
    for item in items:
        if not any(True for _ in item.iter_markers("needs_task")):
            continue
        found = use_case_of(Path(str(item.path)))
        if found is not None:
            by_use_case.setdefault(found, []).append(item)
    for (root, use_case), group in by_use_case.items():
        if (root, use_case) not in cache:
            repo = repo_root(root) if (root / "uv.lock").is_file() else root
            cache[(root, use_case)] = implemented_tasks(*source_dirs(repo, use_case))
        apply_task_gates(group, cache[(root, use_case)])
