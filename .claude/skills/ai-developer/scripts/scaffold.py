"""Scaffold the mono-repo root and individual projects, following monorepo-conventions.md.

Usage:
    python scaffold.py root    --repo <repo-root> [--name <gradle-root-name>]
    python scaffold.py app     --repo <repo-root> --name <use-case> [--description "..."]
    python scaffold.py lib     --repo <repo-root> --name common-<concern> [--description "..."]

Idempotent and safe: files that already exist are never overwritten (reported as "kept"),
so it can be rerun on a repository that has evolved. `root` also appends missing build
entries to .gitignore and, if Gradle is available (`--gradle <path>` or on PATH), generates
the Gradle wrapper so the repository builds with ./gradlew.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
GITIGNORE_LINES = [".venv/", ".gradle/", "build/", ".terraform/", "*.tfstate", "*.tfstate.*", "deploy/local/.env"]
GRADLE_VERSION_FALLBACK = "9.9.4"


def render(text, values):
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def copy_tree(src, dst, values, report):
    for f in sorted(src.rglob("*")):
        if f.is_dir():
            continue
        target = dst / f.relative_to(src)
        if target.exists():
            report.append(f"kept     {target}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(f.read_text(encoding="utf-8"), values), encoding="utf-8", newline="\n")
        report.append(f"created  {target}")


def uv_minor():
    exe = shutil.which("uv")
    if exe:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout
        m = re.search(r"(\d+)\.(\d+)", out)
        if m:
            return f"{m.group(1)}.{m.group(2)}"
    return "0.13"


def root(repo, name, gradle, report):
    copy_tree(ASSETS / "monorepo", repo, {"repo_name": name}, report)
    for area in ("apps", "libs", "qe/itest", "qe/e2e", "qe/nft", "qe/ab-testing", "deploy"):
        (repo / area).mkdir(parents=True, exist_ok=True)
    gi = repo / ".gitignore"
    existing = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    missing = [line for line in GITIGNORE_LINES if line not in existing]
    if missing:
        with gi.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write("\n# Mono-repo build outputs (ai-developer)\n" + "\n".join(missing) + "\n")
        report.append(f"updated  {gi} (+{', '.join(missing)})")
    if (repo / "gradlew").exists():
        report.append("kept     gradle wrapper")
        return
    exe = gradle or shutil.which("gradle")
    if not exe:
        report.append("TODO     Gradle not found: run `gradle wrapper` once Gradle is installed, then commit gradlew* and gradle/wrapper/")
        return
    r = subprocess.run([exe, "wrapper", "--gradle-version", GRADLE_VERSION_FALLBACK, "--no-daemon", "-q"],
                       cwd=repo, capture_output=True, text=True, shell=sys.platform == "win32")
    report.append("created  gradle wrapper" if r.returncode == 0 else f"FAILED   gradle wrapper: {r.stderr.strip()[-400:]}")


def project(kind, repo, name, description, report):
    if not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", name):
        raise SystemExit(f"name {name!r} must be kebab-case")
    if kind == "lib" and not name.startswith("common-"):
        raise SystemExit("library names start with common- (monorepo-conventions.md §2)")
    package = name.replace("-", "_")
    dest = repo / ("apps" if kind == "app" else "libs") / name
    values = {"name": name, "package": package, "description": description or f"{name} ({kind})", "uv_minor": uv_minor()}
    copy_tree(ASSETS / "project-templates" / kind, dest, values, report)
    for rel, content in ((f"src/{package}/__init__.py", f'"""{values["description"]}"""\n'),
                         (f"src/{package}/py.typed", ""),
                         ("tests/unit/__init__.py", "")):
        f = dest / rel
        if f.exists():
            report.append(f"kept     {f}")
        else:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content, encoding="utf-8", newline="\n")
            report.append(f"created  {f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["root", "app", "lib"])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--name")
    ap.add_argument("--description", default="")
    ap.add_argument("--gradle", help="path to a gradle executable for generating the wrapper")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    report = []
    if a.kind == "root":
        root(repo, a.name or repo.name, a.gradle, report)
    else:
        if not a.name:
            raise SystemExit("--name is required for app and lib")
        if not (repo / "settings.gradle.kts").exists():
            raise SystemExit("mono-repo root not scaffolded yet: run `scaffold.py root` first")
        project(a.kind, repo, a.name, a.description, report)
    print("\n".join(report))


if __name__ == "__main__":
    main()
