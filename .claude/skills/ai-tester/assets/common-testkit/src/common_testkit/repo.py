"""Locate the mono-repo root and an app's folder from any test file."""

from __future__ import annotations

from pathlib import Path


def repo_root(start: Path | None = None) -> Path:
    """The nearest ancestor holding ``uv.lock`` (the workspace root)."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / "uv.lock").is_file():
            return folder
    raise FileNotFoundError(f"no uv.lock above {here}")


def app_dir(use_case: str, start: Path | None = None) -> Path:
    """``apps/<use_case>`` in the repo that contains ``start``."""
    folder = repo_root(start) / "apps" / use_case
    if not folder.is_dir():
        raise FileNotFoundError(f"app folder {folder} does not exist")
    return folder
