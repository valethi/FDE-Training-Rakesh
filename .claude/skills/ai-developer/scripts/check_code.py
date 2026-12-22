"""Check an app and its libraries against the mono-repo conventions and the implementation plan.

Usage:
    python check_code.py --repo <repo-root> --app <use-case> --plan <work-items.json>
                         [--milestones M0,M1] [--tasks T-001,T-034] [--write-traceability]

Checks (exit 1 if any FAIL):
  1 layout       root build files exist; app and every lib it uses have build.gradle.kts with the right
                 plugin, pyproject name per convention, src/<package>/__init__.py and tests/unit/
  2 workspace    every common-* dependency is declared with { workspace = true }
  3 imports      the app imports no other app; libs import no app; a lib or app imports only the
                 common_* packages it declares as dependencies
  4 hygiene      no hard-coded secrets (API key patterns; a test fake is allowed on a line marked
                 `# pragma: allowlist secret`), no print() in library code, no
                 subprocess shell=True, no eval/exec, no pickle
  5 tasks        every in-scope developer task (plan components C-nn or repo) has an
                 `Implements:` marker in a module docstring of the app or its libs
  6 tests        every in-scope developer task has at least one test marked covers(<task or one
                 of the IDs it covers>)
Tasks whose components are only ci, infra, ops, docs, governance or security belong to
ai-devops or to people, and are reported as "owned elsewhere".
With --write-traceability, writes apps/<use-case>/TRACEABILITY.md from the markers.
"""

import argparse
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

NON_CODE = {"ci", "infra", "ops", "docs", "governance", "security"}
SECRET = re.compile(r"(sk-ant-[A-Za-z0-9_-]{10,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
IMPLEMENTS = re.compile(r"Implements:\s*([A-Z0-9 ,.\-]+)")


def expand(ids):
    out = set()
    for i in ids:
        m = re.match(r"^(.*?-)(\d+)\.\.(?:\1)?(\d+)$", i)
        if m:
            out |= {f"{m.group(1)}{n:0{len(m.group(2))}d}" for n in range(int(m.group(2)), int(m.group(3)) + 1)}
        else:
            out.add(i)
    return out


def pyproject(p):
    return tomllib.loads((p / "pyproject.toml").read_text(encoding="utf-8"))


def deps_of(proj):
    names = []
    for d in proj.get("project", {}).get("dependencies", []):
        names.append(re.split(r"[<>=!~;\[ ]", d, maxsplit=1)[0].strip().lower())
    return names


def py_files(p):
    return [f for f in p.rglob("*.py") if "__pycache__" not in f.parts and ".venv" not in f.parts]


def imports(f):
    try:
        tree = ast.parse(f.read_text(encoding="utf-8"))
    except SyntaxError as e:
        return None, e
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            mods.add(n.module.split(".")[0])
    return mods, tree


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--app", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--milestones", default="")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--write-traceability", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    app = repo / "apps" / a.app
    results = []

    def check(name, issues, detail=""):
        results.append(not issues)
        print(f"{'PASS' if not issues else 'FAIL'}  {name}: {detail}{'issues: ' + str(issues) if issues else 'ok'}")

    # 1 layout
    issues = [f"missing {f}" for f in ("settings.gradle.kts", "build.gradle.kts", "pyproject.toml", "ruff.toml",
                                         "mypy.ini", "build-logic/settings.gradle.kts") if not (repo / f).exists()]
    if not app.is_dir():
        raise SystemExit(f"app folder {app} not found")
    app_proj = pyproject(app)
    lib_names = [d for d in deps_of(app_proj) if d.startswith("common-")]
    projects = [("app", a.app, app)] + [("lib", n, repo / "libs" / n) for n in lib_names]
    for kind, name, p in projects:
        if not p.is_dir():
            issues.append(f"{name}: folder missing")
            continue
        build = (p / "build.gradle.kts").read_text(encoding="utf-8") if (p / "build.gradle.kts").exists() else ""
        if f'id("monorepo.python-{kind}")' not in build:
            issues.append(f"{name}: build.gradle.kts must apply monorepo.python-{kind}")
        if pyproject(p).get("project", {}).get("name") != name:
            issues.append(f"{name}: pyproject name must be {name}")
        pkg = name.replace("-", "_")
        if not (p / "src" / pkg / "__init__.py").exists():
            issues.append(f"{name}: src/{pkg}/__init__.py missing")
        if not (p / "tests" / "unit").is_dir():
            issues.append(f"{name}: tests/unit missing")
    check("1 layout", issues, f"{len(projects)} projects; ")

    # 2 workspace sources
    issues = []
    for kind, name, p in projects:
        if not p.is_dir():
            continue
        proj = pyproject(p)
        sources = proj.get("tool", {}).get("uv", {}).get("sources", {})
        for d in deps_of(proj):
            if d.startswith("common-") and sources.get(d, {}).get("workspace") is not True:
                issues.append(f"{name}: {d} not declared {{ workspace = true }}")
    check("2 workspace dependencies", issues)

    # 3 imports and 4 hygiene
    app_pkgs = {d.name.replace("-", "_") for d in (repo / "apps").iterdir() if d.is_dir()}
    imp_issues, hyg_issues = [], []
    implements, covers = {}, {}
    for kind, name, p in projects:
        if not p.is_dir():
            continue
        own = name.replace("-", "_")
        allowed = {d.replace("-", "_") for d in deps_of(pyproject(p)) if d.startswith("common-")}
        for f in py_files(p):
            rel = f.relative_to(repo).as_posix()
            mods, tree = imports(f)
            if mods is None:
                imp_issues.append(f"{rel}: syntax error {tree}")
                continue
            for m in mods:
                if m in app_pkgs and m != own:
                    imp_issues.append(f"{rel}: imports app package {m}")
                if m.startswith("common_") and m != own and m not in allowed and "/tests/" not in rel:
                    imp_issues.append(f"{rel}: imports {m} without declaring it")
            text = f.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                if SECRET.search(line) and "pragma: allowlist secret" not in line:
                    hyg_issues.append(f"{rel}:{lineno} looks like a hard-coded secret")
            for n in ast.walk(tree):
                if isinstance(n, ast.Call):
                    fn = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
                    if fn in ("eval", "exec") and "/tests/" not in rel:
                        hyg_issues.append(f"{rel}:{n.lineno} {fn}()")
                    if fn == "print" and kind == "lib" and "/src/" in rel:
                        hyg_issues.append(f"{rel}:{n.lineno} print() in library code")
                    if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in n.keywords):
                        hyg_issues.append(f"{rel}:{n.lineno} shell=True")
            if re.search(r"^\s*import pickle|^\s*from pickle", text, re.M):
                hyg_issues.append(f"{rel}: pickle")
            doc = ast.get_docstring(tree) or ""
            if "/src/" in rel:
                for m in IMPLEMENTS.finditer(doc):
                    for i in re.split(r"[,\s]+", m.group(1).strip()):
                        if i:
                            implements.setdefault(i.rstrip("."), set()).add(rel)
            if "/tests/" in rel:
                for c in re.finditer(r"covers\(([^)]*)\)", text):
                    for i in re.findall(r"['\"]([^'\"]+)['\"]", c.group(1)):
                        covers.setdefault(i, set()).add(rel)
    check("3 import boundaries", imp_issues)
    check("4 code hygiene", hyg_issues)

    # 5 and 6 tasks
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    ms = {m.strip() for m in a.milestones.split(",") if m.strip()}
    ts = {t.strip() for t in a.tasks.split(",") if t.strip()}
    scope = [t for t in plan["tasks"] if (not ms and not ts) or t["milestone"] in ms or t["id"] in ts]
    mine = [t for t in scope if not set(t.get("components", [])) <= NON_CODE]
    elsewhere = [t["id"] for t in scope if t not in mine]
    no_impl = [t["id"] for t in mine if t["id"] not in implements]
    no_test = [t["id"] for t in mine if not ({t["id"]} | expand(t.get("covers", []))) & set(covers)]
    check("5 tasks implemented", no_impl, f"{len(mine)} developer tasks in scope; owned elsewhere: {elsewhere or 'none'}; ")
    check("6 tasks tested", no_test, f"{len(covers)} distinct IDs covered by tests; ")

    if a.write_traceability:
        L = ["# Traceability", "", "<!-- Generated by ai-developer check_code.py from `Implements:` docstrings and "
             "`covers(...)` test markers. Do not edit by hand. -->", "",
             "| Task | Title | Implemented in | Tests covering the task or its IDs |",
             "|------|-------|----------------|-----------------------------------|"]
        for t in mine:
            ids = {t["id"]} | expand(t.get("covers", []))
            tests = sorted({f for i in ids for f in covers.get(i, ())})
            L.append(f"| {t['id']} | {t['title']} | {'<br>'.join(sorted(implements.get(t['id'], []))) or '—'} | "
                     f"{'<br>'.join(tests) or '—'} |")
        if elsewhere:
            L += ["", f"Owned by other skills or people: {', '.join(elsewhere)}."]
        L += ["", "## Requirement and control IDs referenced", "", "| ID | Modules | Tests |", "|----|---------|-------|"]
        for i in sorted(set(implements) | set(covers), key=lambda x: (x.split("-")[0], x)):
            if i.startswith("T-"):
                continue
            L.append(f"| {i} | {len(implements.get(i, ()))} | {len(covers.get(i, ()))} |")
        (app / "TRACEABILITY.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {app / 'TRACEABILITY.md'}")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
