#!/usr/bin/env python3
"""Scaffold the delivery layer of the mono-repo: CI/CD, Argo CD, Terraform, local stack, per-app wiring.

Usage:
  python scaffold_delivery.py repo --repo . --github-repository OWNER/REPO [--prefix ies] [--region eu-west-1]
                                   [--nonprod-account 111111111111] [--prod-account 222222222222]
  python scaffold_delivery.py app  --repo . --app invoice-extraction-service [--port 8000] [--tasks T-046,T-051]

repo  copies assets/repo (.github workflows, composite action, CI scripts and their tests, CODEOWNERS,
      Dependabot, PR template; deploy/argocd; deploy/terraform modules, stack and bootstrap; the four
      environment roots; deploy/local shared services), filling in the placeholders.
app   wires one app: chart deploy/charts/<app> (from assets/app/chart), deploy/<env>/apps/<app>/values.yaml
      for every environment, the app's entry in every terraform.tfvars `apps` map, its namespace in the
      Argo CD `workloads` AppProject, and a service in deploy/local/compose.yaml.

Idempotent: existing files are never overwritten (reported as `kept`), and entries already present are
left alone, so rerunning after an upgrade only adds what is missing. Standard library only.
Environments: dev and test in the non-production account, pre-prod and prod in the production
account; VPC CIDRs 10.10/16, 10.20/16, 10.30/16, 10.40/16 (must match terraform.tfvars).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ASSETS = SKILL / "assets"
ENVS = {"dev": 10, "test": 20, "pre-prod": 30, "prod": 40}
PROD_ACCOUNT_ENVS = {"pre-prod", "prod"}
APP_NAME = re.compile(r"^[a-z][a-z0-9-]{1,40}[a-z0-9]$")
BINARY = {".png", ".jpg", ".zip", ".ico"}


class Scaffold:
    def __init__(self, root: Path, values: dict[str, str]) -> None:
        self.root = root
        self.values = values
        self.created: list[str] = []
        self.kept: list[str] = []
        self.updated: list[str] = []

    def fill(self, text: str, extra: dict[str, str] | None = None) -> str:
        for key, value in {**self.values, **(extra or {})}.items():
            text = text.replace(f"__{key}__", value)
        return text

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        if path.exists():
            self.kept.append(rel)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        if rel.endswith(".sh"):
            path.chmod(0o755)
        self.created.append(rel)

    def copy_tree(self, src: Path, dst_rel: str, extra: dict[str, str] | None = None) -> None:
        for path in sorted(src.rglob("*")):
            if path.is_dir() or "__pycache__" in path.parts:
                continue
            rel = f"{dst_rel}/{path.relative_to(src).as_posix()}".lstrip("/")
            if path.suffix in BINARY or path.name == ".terraform.lock.hcl":
                if not (self.root / rel).exists():
                    (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
                    (self.root / rel).write_bytes(path.read_bytes())
                    self.created.append(rel)
                else:
                    self.kept.append(rel)
                continue
            self.write(rel, self.fill(path.read_text(encoding="utf-8"), extra))

    def report(self) -> None:
        for label, items in (("created", self.created), ("updated", self.updated), ("kept", self.kept)):
            if items:
                print(f"{label} ({len(items)}):")
                for item in items[:200]:
                    print(f"  {item}")
        paths = {rel.split(" (", 1)[0] for rel in self.created + self.updated}
        leftovers = sorted(
            {
                m
                for rel in paths
                if (self.root / rel).suffix not in BINARY
                for m in re.findall(r"__[A-Z_]+__", (self.root / rel).read_text(encoding="utf-8", errors="ignore"))
            }
        )
        if leftovers:
            print(f"warning: unfilled placeholders: {', '.join(leftovers)}")


def account(values: dict[str, str], env: str) -> str:
    return values["PROD_ACCOUNT"] if env in PROD_ACCOUNT_ENVS else values["NONPROD_ACCOUNT"]


def cmd_repo(args: argparse.Namespace) -> int:
    owner, _, name = args.github_repository.partition("/")
    if not owner or not name:
        print("error: --github-repository must be OWNER/REPO", file=sys.stderr)
        return 2
    values = {
        "GITHUB_REPOSITORY": args.github_repository,
        "GITHUB_ORG": owner,
        "PREFIX": args.prefix,
        "REGION": args.region,
        "NONPROD_ACCOUNT": args.nonprod_account,
        "PROD_ACCOUNT": args.prod_account,
    }
    s = Scaffold(args.repo, values)
    s.copy_tree(ASSETS / "repo", "")
    s.report()
    print(
        "\nnext: scaffold_delivery.py app --app <name> for each app; replace TODO(platform) values; "
        "run check_devops.py --run-tools"
    )
    return 0


def _insert_tfvars_app(path: Path, block: str, app: str) -> bool:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^apps = \{\n(?P<body>.*?)^\}\n", text, re.S | re.M)
    if not m:
        raise SystemExit(f"error: {path} has no top-level `apps = {{ ... }}` block")
    if re.search(rf"^\s+{re.escape(app)}\s*=\s*\{{", m.group("body"), re.M):
        return False
    path.write_text(text[: m.end("body")] + block + text[m.end("body") :], encoding="utf-8", newline="\n")
    return True


def _add_project_destination(path: Path, app: str) -> bool:
    text = path.read_text(encoding="utf-8")
    if re.search(rf"namespace: {re.escape(app)}\s*$", text, re.M):
        return False
    entry = f"    - server: https://kubernetes.default.svc\n      namespace: {app}\n"
    if re.search(r"^  destinations: \[\].*$", text, re.M):
        text = re.sub(r"^  destinations: \[\].*$", "  destinations:\n" + entry.rstrip("\n"), text, count=1, flags=re.M)
    else:
        m = re.search(r"^  destinations:\n((?:    .*\n)+)", text, re.M)
        if not m:
            raise SystemExit(f"error: {path} has no spec.destinations list")
        text = text[: m.end()] + entry + text[m.end() :]
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


def cmd_app(args: argparse.Namespace) -> int:
    app = args.app
    if not APP_NAME.match(app):
        print(f"error: app name {app!r} must be kebab-case (3-42 characters)", file=sys.stderr)
        return 2
    root = args.repo
    tfvars = root / "deploy/dev/terraform/terraform.tfvars"
    if not tfvars.is_file():
        print(
            "error: run `scaffold_delivery.py repo` first (deploy/dev/terraform/terraform.tfvars missing)",
            file=sys.stderr,
        )
        return 2
    region = re.search(r'^region\s*=\s*"([^"]+)"', tfvars.read_text(encoding="utf-8"), re.M)
    prefix = re.search(r'^name_prefix\s*=\s*"([^"]+)"', tfvars.read_text(encoding="utf-8"), re.M)
    accounts = {}
    for env in ENVS:
        tv = (root / "deploy" / env / "terraform/terraform.tfvars").read_text(encoding="utf-8")
        acct = re.search(r'^account_id\s*=\s*"([^"]+)"', tv, re.M)
        accounts[env] = acct.group(1) if acct else "000000000000"
    values = {
        "APP": app,
        "REGION": region.group(1) if region else "eu-west-1",
        "PREFIX": prefix.group(1) if prefix else "app",
        "PORT": str(args.port),
        "TASKS": args.tasks.replace(",", ", ") if args.tasks else "T-046",
    }
    s = Scaffold(root, values)
    if not (root / "apps" / app / "Dockerfile").is_file():
        print(f"warning: apps/{app}/Dockerfile not found (ai-developer creates it); wiring anyway")
    s.copy_tree(ASSETS / "app/chart", f"deploy/charts/{app}")
    template = (ASSETS / "app/values-env.yaml").read_text(encoding="utf-8")
    for env, n in ENVS.items():
        s.write(
            f"deploy/{env}/apps/{app}/values.yaml",
            s.fill(template, {"ENV": env, "N": str(n), "ACCOUNT": accounts[env]}),
        )
    block = s.fill((ASSETS / "app/tfvars-entry.hcl").read_text(encoding="utf-8"))
    for env in ENVS:
        path = root / "deploy" / env / "terraform/terraform.tfvars"
        (s.updated if _insert_tfvars_app(path, block, app) else s.kept).append(
            f"{path.relative_to(root).as_posix()} (apps.{app})"
        )
    project = root / "deploy/argocd/projects/workloads.yaml"
    if project.is_file():
        (s.updated if _add_project_destination(project, app) else s.kept).append(
            f"deploy/argocd/projects/workloads.yaml ({app})"
        )
    compose = root / "deploy/local/compose.yaml"
    if compose.is_file():
        text = compose.read_text(encoding="utf-8")
        if re.search(rf"^  {re.escape(app)}:\s*$", text, re.M):
            s.kept.append(f"deploy/local/compose.yaml ({app})")
        else:
            service = s.fill((ASSETS / "app/compose-service.yaml").read_text(encoding="utf-8"))
            text = text.replace("\nservices:\n", "\nservices:" + service, 1)
            compose.write_text(text, encoding="utf-8", newline="\n")
            s.updated.append(f"deploy/local/compose.yaml ({app})")
    s.report()
    print(
        f"\nnext: set env vars and secrets in deploy/*/apps/{app}/values.yaml and apps.{app} in terraform.tfvars; "
        "run check_devops.py --use-case " + app + " --run-tools"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("repo", help="repository-wide delivery skeleton")
    r.add_argument("--repo", type=Path, default=Path.cwd())
    r.add_argument("--github-repository", required=True, help="OWNER/REPO")
    r.add_argument("--prefix", default="app", help="short resource-name prefix, e.g. ies")
    r.add_argument("--region", default="eu-west-1")
    r.add_argument("--nonprod-account", default="111111111111")
    r.add_argument("--prod-account", default="222222222222")
    a = sub.add_parser("app", help="wire one app into charts, environments, Terraform, Argo CD and compose")
    a.add_argument("--repo", type=Path, default=Path.cwd())
    a.add_argument("--app", required=True)
    a.add_argument("--port", type=int, default=8000, help="local host port for docker compose")
    a.add_argument("--tasks", default="", help="plan task IDs the chart implements, comma-separated")
    args = ap.parse_args(argv)
    args.repo = args.repo.resolve()
    return cmd_repo(args) if args.cmd == "repo" else cmd_app(args)


if __name__ == "__main__":
    sys.exit(main())
