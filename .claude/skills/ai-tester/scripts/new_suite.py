#!/usr/bin/env python3
"""Scaffold QE suites and the shared test kit. Idempotent: existing files are never overwritten.

Usage:
  python .claude/skills/ai-tester/scripts/new_suite.py --repo . testkit
  python .claude/skills/ai-tester/scripts/new_suite.py --repo . suite --use-case invoice-extraction-service \
      --suite itest|e2e|nft|ab-testing|all

`testkit` copies libs/common-testkit (pytest plugin with needs_task gates, env and Docker guards,
NFT thresholds, A/B statistics) and registers the QE markers in the root pyproject.toml.
`suite` creates qe/<suite>/<use-case>/ (Gradle project, uv workspace member with package = false,
tests/conftest.py and starter tests for the suite type) and qe/waivers/<use-case>.yaml.
Run `./gradlew uvLock` afterwards. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SUITE_TASKS = {"itest": "itest", "e2e": "e2eTest", "nft": "nftTest", "ab-testing": "abTest"}
DESCRIPTIONS = {
    "itest": "Integration tests: the app in-process against Testcontainers (WireMock, LocalStack, Postgres)",
    "e2e": "End-to-end acceptance and contract tests against a running environment (BASE_URL)",
    "nft": "Non-functional tests: load, latency and availability against BASE_URL",
    "ab-testing": "A/B experiments comparing configuration variants with statistics",
}
DEPENDENCIES = {
    "itest": ['"common-testkit"', '"{use_case}"', '"httpx>=0.28"', '"testcontainers>=4.8"'],
    "e2e": ['"common-testkit"', '"httpx>=0.28"', '"pyyaml>=6.0"', '"schemathesis>=4.0"'],
    "nft": ['"common-testkit"', '"httpx>=0.28"', '"locust>=2.32"'],
    "ab-testing": ['"common-testkit"', '"{use_case}"', '"pyyaml>=6.0"'],
}
MARKERS = [
    '    "covers(*ids): plan task, requirement, acceptance-criterion or control IDs this test verifies",',
    '    "live: needs real external services; excluded from unit runs",',
    '    "needs_task(*task_ids): skip until the app implements these plan tasks (common_testkit gates)",',
    '    "docker: needs a Docker daemon (Testcontainers)",',
]


def write(path: Path, text: str, created: list[str], repo: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    created.append(path.relative_to(repo).as_posix())


def operation_ids(repo: Path, use_case: str) -> list[str]:
    spec = repo / "docs" / "use-cases" / use_case / "api" / f"{use_case}-openapi.yaml"
    if not spec.is_file():
        return []
    return sorted(set(re.findall(r"^\s*operationId:\s*([A-Za-z0-9_]+)", spec.read_text(encoding="utf-8"), re.MULTILINE)))


def register_markers(repo: Path) -> bool:
    root = repo / "pyproject.toml"
    text = root.read_text(encoding="utf-8")
    missing = [m for m in MARKERS if m.split(":")[0].strip(' "').split("(")[0] not in text]
    if not missing:
        return False
    if "markers = [" in text:
        text = text.replace("markers = [\n", "markers = [\n" + "\n".join(missing) + "\n", 1)
    else:
        text = text.replace("[tool.pytest.ini_options]\n", "[tool.pytest.ini_options]\nmarkers = [\n" + "\n".join(missing) + "\n]\n", 1)
    root.write_text(text, encoding="utf-8")
    return True


def testkit(repo: Path) -> list[str]:
    created: list[str] = []
    src = ASSETS / "common-testkit"
    for f in sorted(src.rglob("*")):
        if f.is_file():
            write(repo / "libs" / "common-testkit" / f.relative_to(src), f.read_text(encoding="utf-8"), created, repo)
    if register_markers(repo):
        created.append("pyproject.toml (QE markers registered)")
    return created


def suite(repo: Path, use_case: str, name: str) -> list[str]:
    created: list[str] = []
    if not (repo / "libs" / "common-testkit").is_dir():
        created += testkit(repo)
    package = use_case.replace("-", "_")
    deps = [d.format(use_case=use_case) for d in DEPENDENCIES[name]]
    workspace = [d.strip('"') for d in deps if not re.search(r"[<>=]", d)]
    ops = operation_ids(repo, use_case)
    values = {
        "use_case": use_case,
        "package": package,
        "suite": name,
        "suite_task": SUITE_TASKS[name],
        "description": DESCRIPTIONS[name] + f" for {use_case}",
        "dependencies": ", ".join(deps),
        "sources": "\n".join(f"{w} = {{ workspace = true }}" for w in workspace),
        "operation_ids": ", ".join(f'"{o}"' for o in ops) or '"getHealth"',
    }

    def render(text: str) -> str:
        return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], text)

    target = repo / "qe" / name / use_case
    for f in sorted((ASSETS / "suite-templates" / "common").iterdir()):
        if f.name != "waivers.yaml":
            write(target / f.name, render(f.read_text(encoding="utf-8")), created, repo)
    write(target / "tests" / "__init__.py", "", created, repo)
    specific = ASSETS / "suite-templates" / name
    for f in sorted(specific.rglob("*")):
        if f.is_file():
            write(target / f.relative_to(specific), render(f.read_text(encoding="utf-8")), created, repo)
    waivers = (ASSETS / "suite-templates" / "common" / "waivers.yaml").read_text(encoding="utf-8")
    write(repo / "qe" / "waivers" / f"{use_case}.yaml", waivers, created, repo)
    return created


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path("."))
    sub = ap.add_subparsers(dest="kind", required=True)
    sub.add_parser("testkit")
    s = sub.add_parser("suite")
    s.add_argument("--use-case", required=True)
    s.add_argument("--suite", required=True, choices=[*SUITE_TASKS, "all"])
    a = ap.parse_args()
    repo = a.repo.resolve()
    if not (repo / "pyproject.toml").is_file() or not (repo / "settings.gradle.kts").is_file():
        print("error: not a mono-repo root (run the ai-developer scaffold first)", file=sys.stderr)
        return 2
    if a.kind == "testkit":
        created = testkit(repo)
    else:
        if not (repo / "apps" / a.use_case).is_dir():
            print(f"warning: apps/{a.use_case} does not exist yet; suites that import it will not lock", file=sys.stderr)
        names = list(SUITE_TASKS) if a.suite == "all" else [a.suite]
        created = [c for n in names for c in suite(repo, a.use_case, n)]
    for c in created:
        print(f"created {c}")
    if not created:
        print("nothing to do: everything already exists")
    if shutil.which("uv") is None:
        print("note: uv not on PATH; run `./gradlew uvLock` with -Puv=<path> or UV set", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
