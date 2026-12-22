#!/usr/bin/env python3
"""Work out which mono-repo projects a change affects, for GitHub Actions.

Implements: T-002, T-038

  python .github/scripts/affected_projects.py --base <sha-or-ref>   # changed since merge base
  python .github/scripts/affected_projects.py --all                 # everything (nightly, first push)

Rules (monorepo-conventions.md):
  apps/<app>/**         -> the app and every QE suite for it
  libs/<lib>/**         -> the lib, every app and lib that depends on it (transitively), their QE suites
  qe/<suite>/<app>/**   -> that suite
  root build files      -> everything (pyproject.toml, uv.lock, build-logic/, gradle/, *.gradle.kts, ...)
  deploy/**, .github/** -> devops checks
  docs/use-cases/*/api/ -> OpenAPI validation

Writes key=value lines to $GITHUB_OUTPUT when set (JSON lists for matrices), and prints them.
Standard library only, so it runs before any toolchain is installed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

GLOBAL_FILES = {
    "pyproject.toml",
    "uv.lock",
    "settings.gradle.kts",
    "build.gradle.kts",
    "gradle.properties",
    "gradlew",
    "gradlew.bat",
    "ruff.toml",
    "mypy.ini",
    ".python-version",
}
GLOBAL_DIRS = ("build-logic/", "gradle/")
NAME = re.compile(r"^[A-Za-z0-9_.-]+")


@dataclass
class Repo:
    root: Path
    apps: set[str] = field(default_factory=set)
    libs: set[str] = field(default_factory=set)
    suites: dict[str, set[str]] = field(default_factory=dict)  # suite -> {app}
    deps: dict[str, set[str]] = field(default_factory=dict)  # project dir name -> {lib dir names}

    @classmethod
    def scan(cls, root: Path) -> Repo:
        repo = cls(root)
        package_to_lib: dict[str, str] = {}
        for area, names in (("apps", repo.apps), ("libs", repo.libs)):
            for d in sorted((root / area).glob("*/pyproject.toml")):
                names.add(d.parent.name)
                if area == "libs":
                    package_to_lib[_project_name(d)] = d.parent.name
        for d in sorted((root / "qe").glob("*/*/build.gradle.kts")):
            repo.suites.setdefault(d.parent.parent.name, set()).add(d.parent.name)
        for d in [
            *root.glob("apps/*/pyproject.toml"),
            *root.glob("libs/*/pyproject.toml"),
            *root.glob("qe/*/*/pyproject.toml"),
        ]:
            key = "/".join(d.parent.relative_to(root).parts)
            repo.deps[key] = {package_to_lib[n] for n in _dependency_names(d) if n in package_to_lib}
        return repo

    def dependents(self, lib: str) -> set[str]:
        """Project keys (apps/x, libs/y, qe/s/x) that depend on lib, directly or transitively."""
        found: set[str] = set()
        frontier = {lib}
        while frontier:
            nxt = {key for key, libs in self.deps.items() if libs & frontier and key not in found}
            found |= nxt
            frontier = {k.split("/")[1] for k in nxt if k.startswith("libs/")}
        return found


def _project_name(pyproject: Path) -> str:
    return _norm(tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["name"])


def _dependency_names(pyproject: Path) -> set[str]:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    specs = list(data.get("project", {}).get("dependencies", []))
    for group in data.get("dependency-groups", {}).values():
        specs += [s for s in group if isinstance(s, str)]
    return {_norm(m.group(0)) for s in specs if (m := NAME.match(s.strip()))}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


@dataclass
class Result:
    everything: bool = False
    projects: set[str] = field(default_factory=set)  # apps/x, libs/y, qe/s/x
    devops: bool = False
    openapi: bool = False

    def outputs(self, repo: Repo) -> dict[str, str]:
        projects = sorted(self.projects)
        apps = sorted(
            p.split("/")[1] for p in projects if p.startswith("apps/") and (repo.root / p / "Dockerfile").is_file()
        )
        itest = sorted(p.split("/")[2] for p in projects if p.startswith("qe/itest/"))
        return {
            "all": json.dumps(self.everything),
            "projects": json.dumps(projects),
            "check_tasks": " ".join(":" + p.replace("/", ":") + ":check" for p in projects),
            "apps": json.dumps(apps),
            "itest": json.dumps(itest),
            "python": json.dumps(bool(projects)),
            "devops": json.dumps(self.devops or self.everything),
            "openapi": json.dumps(self.openapi or self.everything),
        }


def affected(repo: Repo, changed: list[str]) -> Result:
    res = Result()
    for path in changed:
        parts = path.split("/")
        if path in GLOBAL_FILES or path.startswith(GLOBAL_DIRS):
            res.everything = True
        elif parts[0] == "apps" and len(parts) > 2 and parts[1] in repo.apps:
            res.projects |= _app_and_suites(repo, parts[1])
        elif parts[0] == "libs" and len(parts) > 2 and parts[1] in repo.libs:
            res.projects.add(f"libs/{parts[1]}")
            for key in repo.dependents(parts[1]):
                res.projects.add(key)
                if key.startswith("apps/"):
                    res.projects |= _app_and_suites(repo, key.split("/")[1])
        elif parts[0] == "qe" and len(parts) > 3 and parts[2] in repo.suites.get(parts[1], set()):
            res.projects.add(f"qe/{parts[1]}/{parts[2]}")
        elif parts[0] in ("deploy", ".github"):
            res.devops = True
        if parts[0] == "docs" and "api" in parts:
            res.openapi = True
    if res.everything:
        res.projects = (
            {f"apps/{a}" for a in repo.apps}
            | {f"libs/{lib}" for lib in repo.libs}
            | {f"qe/{s}/{a}" for s, apps in repo.suites.items() for a in apps}
        )
    return res


def _app_and_suites(repo: Repo, app: str) -> set[str]:
    return {f"apps/{app}"} | {f"qe/{s}/{app}" for s, apps in repo.suites.items() if app in apps}


def changed_files(root: Path, base: str) -> list[str]:
    out = subprocess.run(  # noqa: S603
        ["git", "diff", "--name-only", f"{base}...HEAD"],  # noqa: S607
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [line for line in out.splitlines() if line]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--base", help="git ref or SHA to compare with (merge base ... HEAD)")
    group.add_argument("--all", action="store_true", help="treat everything as affected")
    ap.add_argument("--root", type=Path, default=Path.cwd())
    args = ap.parse_args(argv)

    repo = Repo.scan(args.root)
    no_base = args.all or not args.base or set(args.base) == {"0"}
    res = affected(repo, ["pyproject.toml"] if no_base else changed_files(args.root, args.base))
    lines = [f"{k}={v}" for k, v in res.outputs(repo).items()]
    print("\n".join(lines))
    if out := os.environ.get("GITHUB_OUTPUT"):
        with open(out, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
