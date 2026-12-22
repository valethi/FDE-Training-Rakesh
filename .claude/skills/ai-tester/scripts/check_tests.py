#!/usr/bin/env python3
"""Check a use case's QE suites against the mono-repo conventions and the plan.

Usage:
  uv run python .claude/skills/ai-tester/scripts/check_tests.py --repo . --use-case invoice-extraction-service
      [--plan PATH] [--plan-doc PATH] [--spec PATH] [--write-traceability]

Checks:
  1 layout       qe/{itest,e2e,nft,ab-testing}/<use-case> each have build.gradle.kts (monorepo.python-qe),
                 pyproject.toml named <use-case>-<suite> with `package = false`, and tests/test_*.py
  2 dependencies every suite depends on common-testkit as a workspace source; e2e and nft depend on
                 no app and no other common-* library (black box)
  3 black box    e2e and nft tests import neither the app package nor common_* (except common_testkit)
  4 markers      every test has covers(...); needs_task IDs exist in the plan
  5 hygiene      no hard-coded secrets (test fakes on a line marked `# pragma: allowlist secret`),
                 no hard-coded hosts other than localhost/127.0.0.1/example.*, container images pinned
                 (no `:latest`, no untagged *_IMAGE constants)
  6 coverage     every milestone exit criterion (EXIT-Mn), every ID in the plan's acceptance mapping,
                 every NFR the plan covers and every API operationId is verified by a qe/ or unit test,
                 or waived in qe/waivers/<use-case>.yaml with a reason and an owner
With --write-traceability, writes qe/TRACEABILITY-<use-case>.md (status: active / waits for T-nnn / waived).
Needs PyYAML (present in the workspace: run it with `uv run python`).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: run this script with `uv run python ...` from the repo root")

SUITES = {"itest": "itest", "e2e": "e2eTest", "nft": "nftTest", "ab-testing": "abTest"}
BLACK_BOX = {"e2e", "nft"}
SECRET = re.compile(r"(sk-ant-[A-Za-z0-9_-]{10,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
URL = re.compile(r"https?://([A-Za-z0-9.-]+)")
ALLOWED_HOSTS = re.compile(r"^(localhost|127\.0\.0\.1|0\.0\.0\.0|[a-z0-9.-]*example\.(com|org|net)|testserver)$")
IMPLEMENTS = re.compile(r"^\s*(?:\"\"\"|''')?\s*Implements:\s*([A-Za-z0-9 ,.\-]+)", re.MULTILINE)
ID = re.compile(r"\b(?:FR|NFR|BR|US|SC|INT|ADR)-[A-Z0-9]+(?:-\d+)?\b")


@dataclass
class TestInfo:
    suite: str
    file: str
    name: str
    covers: set[str] = field(default_factory=set)
    needs: set[str] = field(default_factory=set)
    live: bool = False


def mark_args(node: ast.expr) -> list[tuple[str, list[str]]]:
    """[(marker name, string args)] for pytest.mark.<name>(...) expressions, lists included."""
    out: list[tuple[str, list[str]]] = []
    items = node.elts if isinstance(node, ast.List | ast.Tuple) else [node]
    for item in items:
        call = item if isinstance(item, ast.Call) else None
        target = call.func if call else item
        if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Attribute) and target.value.attr == "mark":
            args = [a.value for a in (call.args if call else []) if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            out.append((target.attr, args))
    return out


def scan_tests(folder: Path, suite: str, repo: Path) -> tuple[list[TestInfo], list[ast.Module], list[Path]]:
    tests: list[TestInfo] = []
    trees, files = [], []
    for f in sorted(folder.rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        trees.append(tree)
        files.append(f)
        if not f.name.startswith("test_"):
            continue
        module_marks: list[tuple[str, list[str]]] = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
                module_marks += mark_args(node.value)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test_"):
                info = TestInfo(suite, f.relative_to(repo).as_posix(), node.name)
                for name, args in module_marks + [m for d in node.decorator_list for m in mark_args(d)]:
                    if name == "covers":
                        info.covers.update(args)
                    elif name == "needs_task":
                        info.needs.update(args)
                    elif name == "live":
                        info.live = True
                tests.append(info)
    return tests, trees, files


def implemented(repo: Path, use_case: str) -> set[str]:
    found: set[str] = set()
    dirs = [repo / "apps" / use_case / "src", *[p for p in (repo / "libs").glob("*/src") if p.parent.name != "common-testkit"]]
    for d in dirs:
        for f in d.rglob("*.py"):
            for m in IMPLEMENTS.finditer(f.read_text(encoding="utf-8")):
                found.update(re.findall(r"T-\d{3}", m.group(1)))
    return found


def acceptance_ids(plan_doc: Path) -> set[str]:
    """IDs in the plan's acceptance-mapping table (the section titled '... Acceptance Mapping')."""
    if not plan_doc.is_file():
        return set()
    text = plan_doc.read_text(encoding="utf-8")
    m = re.search(r"^#+ [\d.]*\s*Acceptance Mapping\s*$(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    if not m:
        return set()
    ids: set[str] = set()
    for line in m.group(1).splitlines():
        if line.startswith("|") and not line.startswith("|--"):
            first_cell = line.split("|")[1]
            ids.update(ID.findall(first_cell))
    return ids


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--use-case", required=True)
    ap.add_argument("--plan", type=Path)
    ap.add_argument("--plan-doc", type=Path)
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--write-traceability", action="store_true")
    a = ap.parse_args()
    repo, uc = a.repo.resolve(), a.use_case
    docs = repo / "docs" / "use-cases" / uc
    plan = json.loads((a.plan or docs / "plan" / "work-items.json").read_text(encoding="utf-8"))
    plan_doc = a.plan_doc or docs / "plan" / f"{uc}-implementation-plan.md"
    spec_path = a.spec or docs / "api" / f"{uc}-openapi.yaml"
    package = uc.replace("-", "_")
    task_ids = {t["id"] for t in plan["tasks"]}
    results: list[tuple[str, bool, str]] = []

    # 1 layout
    issues: list[str] = []
    dep_issues: list[str] = []
    all_tests: list[TestInfo] = []
    suite_files: dict[str, list[tuple[Path, ast.Module]]] = {}
    for suite in SUITES:
        d = repo / "qe" / suite / uc
        if not d.is_dir():
            issues.append(f"missing qe/{suite}/{uc}")
            continue
        gradle = d / "build.gradle.kts"
        if not gradle.is_file() or "monorepo.python-qe" not in gradle.read_text(encoding="utf-8"):
            issues.append(f"qe/{suite}/{uc}: build.gradle.kts must apply monorepo.python-qe")
        pp = d / "pyproject.toml"
        meta = tomllib.loads(pp.read_text(encoding="utf-8")) if pp.is_file() else {}
        if meta.get("project", {}).get("name") != f"{uc}-{suite}":
            issues.append(f"qe/{suite}/{uc}: project name must be {uc}-{suite}")
        if meta.get("tool", {}).get("uv", {}).get("package") is not False:
            issues.append(f"qe/{suite}/{uc}: set [tool.uv] package = false (a suite is not a package)")
        tests, trees, files = scan_tests(d / "tests", suite, repo) if (d / "tests").is_dir() else ([], [], [])
        if not tests:
            issues.append(f"qe/{suite}/{uc}: no tests in tests/test_*.py")
        all_tests += tests
        suite_files[suite] = list(zip(files, trees, strict=True))
        # 2 dependencies (collected here, reported below)
        deps = meta.get("project", {}).get("dependencies", [])
        names = {re.split(r"[<>=!~\[ ;]", x, maxsplit=1)[0].strip() for x in deps}
        sources = meta.get("tool", {}).get("uv", {}).get("sources", {})
        if "common-testkit" not in names or sources.get("common-testkit") != {"workspace": True}:
            dep_issues.append(f"qe/{suite}/{uc}: depend on common-testkit = {{ workspace = true }}")
        if suite in BLACK_BOX:
            leaked = sorted(n for n in names if (n == uc or n.startswith("common-")) and n != "common-testkit")
            if leaked:
                dep_issues.append(f"qe/{suite}/{uc}: black-box suite must not depend on {leaked}")
    results.append(("1 layout", not issues, "; ".join(issues) or "4 suites; ok"))
    results.append(("2 dependencies", not dep_issues, "; ".join(dep_issues) or "ok"))

    # 3 black box
    bb = []
    for suite in BLACK_BOX:
        for f, tree in suite_files.get(suite, []):
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [n.name for n in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    mods = [node.module]
                for m in mods:
                    top = m.split(".")[0]
                    if top == package or (top.startswith("common_") and top != "common_testkit"):
                        bb.append(f"{f.relative_to(repo).as_posix()}: imports {m}")
    results.append(("3 black box", not bb, "; ".join(bb) or "e2e and nft use only HTTP, commands and common_testkit"))

    # 4 markers
    mk = [f"{t.file}::{t.name} has no covers(...)" for t in all_tests if not t.covers]
    mk += [f"{t.file}::{t.name} needs unknown task {n}" for t in all_tests for n in sorted(t.needs - task_ids)]
    results.append(("4 markers", not mk, "; ".join(mk[:10]) or f"{len(all_tests)} tests, all traced"))

    # 5 hygiene
    hy = []
    for suite, pairs in suite_files.items():
        for f, tree in pairs:
            rel = f.relative_to(repo).as_posix()
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if SECRET.search(line) and "pragma: allowlist secret" not in line:
                    hy.append(f"{rel}:{n} looks like a hard-coded secret")
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for host in URL.findall(node.value):
                        if not ALLOWED_HOSTS.match(host):
                            hy.append(f"{rel}:{node.lineno} hard-coded host {host} (read it from the environment)")
                    if re.fullmatch(r"[\w./-]+/[\w.-]+:latest", node.value):
                        hy.append(f"{rel}:{node.lineno} unpinned image {node.value}")
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_IMAGE") for t in node.targets):
                    v = node.value
                    if not (isinstance(v, ast.Constant) and isinstance(v.value, str) and re.search(r":[\w.-]+$", v.value) and not v.value.endswith(":latest")):
                        hy.append(f"{rel}:{node.lineno} image constant must carry a pinned tag")
    results.append(("5 hygiene", not hy, "; ".join(hy[:10]) or "ok"))

    # 6 coverage
    required: dict[str, str] = {f"EXIT-{m['id']}": "exit criterion" for m in plan["milestones"]}
    for i in sorted(acceptance_ids(plan_doc)):
        required.setdefault(i, "acceptance mapping")
    for t in plan["tasks"]:
        for c in t.get("covers", []):
            if c.startswith("NFR-"):
                required.setdefault(c, "NFR")
    if spec_path.is_file():
        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        for ops in spec.get("paths", {}).values():
            for op in ops.values():
                if isinstance(op, dict) and "operationId" in op:
                    required[op["operationId"]] = "API operation"
    unit_tests: list[TestInfo] = []
    for d in [repo / "apps" / uc / "tests", *(p / "tests" for p in (repo / "libs").glob("*") if (p / "tests").is_dir())]:
        if d.is_dir():
            unit_tests += scan_tests(d, "unit", repo)[0]
    waiver_file = repo / "qe" / "waivers" / f"{uc}.yaml"
    waivers = (yaml.safe_load(waiver_file.read_text(encoding="utf-8")) or {}).get("waivers", {}) if waiver_file.is_file() else {}
    bad_waivers = [k for k, v in waivers.items() if not (isinstance(v, dict) and v.get("reason") and v.get("owner"))]
    built = implemented(repo, uc)
    by_id: dict[str, list[TestInfo]] = defaultdict(list)
    for t in all_tests + unit_tests:
        for c in t.covers:
            by_id[c].append(t)
    missing = sorted(i for i in required if i not in by_id and i not in waivers)
    cov_issues = [f"not verified: {', '.join(missing)}"] if missing else []
    if bad_waivers:
        cov_issues.append(f"waivers need reason and owner: {bad_waivers}")
    covered = sum(1 for i in required if i in by_id)
    results.append(("6 coverage", not cov_issues, "; ".join(cov_issues) or
                    f"{len(required)} required IDs: {covered} tested, {len(required) - covered} waived"))

    if a.write_traceability:
        def status(tests: list[TestInfo], rid: str) -> str:
            if not tests:
                return "waived: " + str(waivers.get(rid, {}).get("owner", "")) if rid in waivers else "MISSING"
            active = [t for t in tests if t.needs <= built]
            if active:
                return "active" + (" (live)" if all(t.live for t in active) else "")
            waiting = sorted({n for t in tests for n in t.needs - built})
            return f"written, waits for {', '.join(waiting)}"

        lines = [
            f"# QE traceability: {uc}", "",
            "<!-- Generated by ai-tester check_tests.py from covers(...) and needs_task(...) markers. Do not edit by hand. -->", "",
            "| Required ID | Kind | Status | Tests |", "|-------------|------|--------|-------|",
        ]
        for rid, kind in sorted(required.items(), key=lambda kv: (kv[1], kv[0])):
            tests = by_id.get(rid, [])
            refs = "<br>".join(sorted({f"{t.suite}: `{Path(t.file).name}::{t.name}`" for t in tests})[:6])
            lines.append(f"| {rid} | {kind} | {status(tests, rid)} | {refs} |")
        lines += ["", "## Suites", "", "| Suite | Tests | Waiting for a task | Live (spend or real env) |", "|-------|-------|--------------------|--------------------------|"]
        for suite in SUITES:
            st = [t for t in all_tests if t.suite == suite]
            lines.append(f"| {suite} | {len(st)} | {sum(1 for t in st if t.needs - built)} | {sum(1 for t in st if t.live)} |")
        out = repo / "qe" / f"TRACEABILITY-{uc}.md"
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {out}")

    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
