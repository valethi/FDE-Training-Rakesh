#!/usr/bin/env python3
"""Check a use case's delivery code (CI/CD, Helm, Argo CD, Terraform) against the mono-repo conventions.

Usage:
  python check_devops.py --repo . --use-case invoice-extraction-service [--run-tools] [--write-traceability]
  python check_devops.py --repo . --all-apps            # every app with a Dockerfile (what CI runs)

Checks:
  1 layout       Dockerfile, chart deploy/charts/<app>, values for every environment, Terraform root per
                 environment (backend, versions, lock file, the app in tfvars), Argo CD bootstrap and
                 ApplicationSet per environment, local compose service, the core workflows and repo files
  2 workflows    every workflow and composite action: no pull_request_target; top-level permissions
                 without write; concurrency; timeout-minutes on every job; actions pinned to commit
                 SHAs; checkout with persist-credentials: false; no untrusted ${{ }} expressions
                 (event, inputs, client_payload, head_ref) inside run scripts; no :latest images
  3 helm         the chart renders with every environment's values (helm on PATH or $HELM; otherwise
                 a static template scan) and meets the runtime contract: non-root, read-only root FS,
                 no privilege escalation, capabilities dropped, seccomp, probes, resources, no SA token,
                 PDB, default-deny NetworkPolicy, internal ingress; values never use the latest tag
  4 argocd       per environment: ApplicationSet with a git files generator over
                 deploy/<env>/apps/*/values.yaml on main, a non-default project, automated prune and
                 self-heal except prod (manual sync); AppProjects never allow '*' source repos
  5 terraform    per root: S3 backend with use_lockfile and encrypt, version-constrained providers,
                 lock file, allowed_account_ids; modules local or version-pinned; no literal passwords,
                 public EKS endpoints or 0.0.0.0/0 ingress rules
  6 traceability every plan task whose components include infra or ci appears in an `Implements:`
                 line under deploy/, .github/ or the app's Dockerfile, or is waived in
                 deploy/waivers/<use-case>.yaml with a reason and an owner
With --run-tools, also runs terraform fmt/validate, helm lint and actionlint when they are available
(paths from $TERRAFORM, $HELM, $ACTIONLINT or PATH). With --write-traceability, writes
deploy/TRACEABILITY-<use-case>.md. Needs PyYAML (run it with `uv run python`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

ENVS = ("dev", "test", "pre-prod", "prod")
CORE_WORKFLOWS = ("ci.yml", "image.yml", "promote.yml", "deployed.yml", "terraform.yml")
REPO_FILES = (".github/CODEOWNERS", ".github/dependabot.yml", ".github/actions/setup-toolchain/action.yml")
SHA_PIN = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
UNTRUSTED = re.compile(r"\$\{\{[^}]*\b(github\.event\.|github\.head_ref|inputs\.|client_payload)[^}]*\}\}")
IMPLEMENTS = re.compile(r"Implements:\s*([^\n]*)")
TASK = re.compile(r"\bT-\d{3}\b")
DEVOPS_COMPONENTS = {"infra", "ci"}
INGRESS_RULE = re.compile(
    r'resource\s+"aws_(vpc_security_group_ingress_rule|security_group_rule)"[^{]*\{(?P<b>.*?)\n\}', re.S
)


class Report:
    def __init__(self) -> None:
        self.results: list[tuple[str, list[str], str]] = []

    def add(self, name: str, issues: list[str], detail: str) -> None:
        self.results.append((name, issues, detail))

    def print(self) -> bool:
        for name, issues, detail in self.results:
            print(f"{'PASS' if not issues else 'FAIL'}  {name}: {detail if not issues else f'{len(issues)} issue(s)'}")
            for issue in issues[:40]:
                print(f"        - {issue}")
            if len(issues) > 40:
                print(f"        ... and {len(issues) - 40} more")
        passed = sum(1 for _, issues, _ in self.results if not issues)
        print(f"\n{passed}/{len(self.results)} checks passed")
        return passed == len(self.results)


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def tool(name: str) -> str | None:
    return os.environ.get(name.upper()) or shutil.which(name)


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)  # noqa: S603


def load_yaml_docs(path: Path) -> list[Any]:
    return [d for d in yaml.safe_load_all(path.read_text(encoding="utf-8")) if d is not None]


# 1 layout ------------------------------------------------------------------------------------------
def check_layout(root: Path, apps: list[str]) -> tuple[list[str], str]:
    issues: list[str] = []
    for app in apps:
        required = [
            f"apps/{app}/Dockerfile",
            f"deploy/charts/{app}/Chart.yaml",
            f"deploy/charts/{app}/values.yaml",
            *(f"deploy/{env}/apps/{app}/values.yaml" for env in ENVS),
        ]
        issues += [f"missing {p}" for p in required if not (root / p).is_file()]
        compose = root / "deploy/local/compose.yaml"
        if not compose.is_file():
            issues.append("missing deploy/local/compose.yaml")
        elif f"apps/{app}/Dockerfile" not in compose.read_text(encoding="utf-8"):
            issues.append(f"deploy/local/compose.yaml builds no service from apps/{app}/Dockerfile")
    for env in ENVS:
        tf = root / "deploy" / env / "terraform"
        for name in ("backend.tf", "versions.tf", "main.tf", "terraform.tfvars", ".terraform.lock.hcl"):
            if not (tf / name).is_file():
                issues.append(f"missing deploy/{env}/terraform/{name}")
        tfvars = tf / "terraform.tfvars"
        if tfvars.is_file():
            text = tfvars.read_text(encoding="utf-8")
            issues += [f"deploy/{env}/terraform/terraform.tfvars: app {a} not in apps" for a in apps if a not in text]
        for p in (f"deploy/argocd/bootstrap/{env}.yaml", f"deploy/argocd/clusters/{env}/workloads.yaml"):
            if not (root / p).is_file():
                issues.append(f"missing {p}")
    issues += [
        f"missing .github/workflows/{w}" for w in CORE_WORKFLOWS if not (root / ".github/workflows" / w).is_file()
    ]
    issues += [f"missing {p}" for p in REPO_FILES if not (root / p).is_file()]
    return issues, f"{len(apps)} app(s) x {len(ENVS)} environments, {len(CORE_WORKFLOWS)} core workflows"


# 2 workflows ---------------------------------------------------------------------------------------
def _steps(doc: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    for job_id, job in (doc.get("jobs") or {}).items():
        for step in job.get("steps") or []:
            yield job_id, step
    for step in (doc.get("runs") or {}).get("steps") or []:
        yield "(composite)", step


def check_workflows(root: Path) -> tuple[list[str], str]:
    issues: list[str] = []
    files = sorted((root / ".github/workflows").glob("*.y*ml")) + sorted(
        (root / ".github/actions").glob("*/action.y*ml")
    )
    for path in files:
        name = rel(path, root)
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        is_action = path.name.startswith("action.")
        if not is_action:
            triggers = doc.get("on", doc.get(True)) or {}
            trigger_names = [triggers] if isinstance(triggers, str) else list(triggers)
            if "pull_request_target" in trigger_names:
                issues.append(f"{name}: pull_request_target runs untrusted PR code with secrets; use pull_request")
            perms = doc.get("permissions")
            if perms is None:
                issues.append(f"{name}: no top-level permissions (default token scope is too broad)")
            elif perms == "write-all" or (isinstance(perms, dict) and "write" in perms.values()):
                issues.append(f"{name}: top-level permissions grant write; grant write per job instead")
            reusable = "workflow_call" in trigger_names
            jobs = doc.get("jobs") or {}
            if "concurrency" not in doc and not (reusable and all("concurrency" in j for j in jobs.values())):
                issues.append(f"{name}: no concurrency group")
            for job_id, job in jobs.items():
                if "uses" not in job and "timeout-minutes" not in job:
                    issues.append(f"{name}: job {job_id} has no timeout-minutes")
        for job_id, step in _steps(doc):
            uses = step.get("uses")
            if isinstance(uses, str):
                if uses.startswith("docker://"):
                    if uses.endswith(":latest") or ":" not in uses.removeprefix("docker://"):
                        issues.append(f"{name}: {job_id}: unpinned image {uses}")
                elif not uses.startswith("./") and not SHA_PIN.match(uses):
                    issues.append(f"{name}: {job_id}: {uses} is not pinned to a commit SHA")
                if (
                    uses.startswith("actions/checkout@")
                    and (step.get("with") or {}).get("persist-credentials") is not False
                ):
                    issues.append(f"{name}: {job_id}: checkout without persist-credentials: false")
            run = step.get("run")
            if isinstance(run, str):
                issues += [
                    f"{name}: {job_id}: untrusted expression in run script: {m.group(0)}"
                    for m in UNTRUSTED.finditer(run)
                ]
                issues += [f"{name}: {job_id}: :latest image in run script" for _ in re.finditer(r"\S+:latest\b", run)]
    return issues, f"{len(files)} workflow/action file(s)"


# 3 helm --------------------------------------------------------------------------------------------
def _contract_issues(docs: list[dict[str, Any]], where: str) -> list[str]:
    issues: list[str] = []
    kinds = {d.get("kind") for d in docs}
    for kind in ("Deployment", "Service", "ServiceAccount", "PodDisruptionBudget", "NetworkPolicy"):
        if kind not in kinds:
            issues.append(f"{where}: no {kind}")
    if not any(
        d.get("kind") == "NetworkPolicy"
        and d["spec"].get("policyTypes")
        and not d["spec"].get("ingress")
        and not d["spec"].get("egress")
        for d in docs
        if d.get("kind") == "NetworkPolicy"
    ):
        issues.append(f"{where}: no default-deny NetworkPolicy (policyTypes with no rules)")
    for d in docs:
        kind = str(d.get("kind"))
        if kind == "Ingress":
            scheme = (d["metadata"].get("annotations") or {}).get("alb.ingress.kubernetes.io/scheme")
            if scheme != "internal":
                issues.append(f"{where}: Ingress scheme is {scheme!r}, expected internal")
        pod = None
        if kind == "Deployment":
            pod = d["spec"]["template"]["spec"]
        elif kind == "CronJob":
            pod = d["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        if pod is None:
            continue
        ident = f"{where}: {kind} {d['metadata']['name']}"
        psc = pod.get("securityContext") or {}
        if psc.get("runAsNonRoot") is not True:
            issues.append(f"{ident}: runAsNonRoot is not true")
        if (psc.get("seccompProfile") or {}).get("type") != "RuntimeDefault":
            issues.append(f"{ident}: seccompProfile is not RuntimeDefault")
        if pod.get("automountServiceAccountToken") is not False:
            issues.append(f"{ident}: automountServiceAccountToken is not false")
        for c in pod.get("containers") or []:
            cid = f"{ident} container {c['name']}"
            sc = c.get("securityContext") or {}
            if sc.get("readOnlyRootFilesystem") is not True:
                issues.append(f"{cid}: root filesystem is writable")
            if sc.get("allowPrivilegeEscalation") is not False:
                issues.append(f"{cid}: allowPrivilegeEscalation is not false")
            if "ALL" not in ((sc.get("capabilities") or {}).get("drop") or []):
                issues.append(f"{cid}: capabilities not dropped (ALL)")
            res = c.get("resources") or {}
            if not res.get("requests") or "memory" not in (res.get("limits") or {}):
                issues.append(f"{cid}: needs resource requests and a memory limit")
            image = str(c.get("image", ""))
            if image.endswith(":latest") or ("@" not in image and ":" not in image.rsplit("/", 1)[-1]):
                issues.append(f"{cid}: image {image!r} is not pinned")
            if kind == "Deployment" and not (c.get("readinessProbe") and c.get("livenessProbe")):
                issues.append(f"{cid}: needs readiness and liveness probes")
    return issues


def check_helm(root: Path, apps: list[str]) -> tuple[list[str], str]:
    issues: list[str] = []
    helm = tool("helm")
    for app in apps:
        chart = root / "deploy/charts" / app
        if not chart.is_dir():
            continue
        for env in ENVS:
            values = root / "deploy" / env / "apps" / app / "values.yaml"
            if not values.is_file():
                continue
            vdoc = yaml.safe_load(values.read_text(encoding="utf-8")) or {}
            if str((vdoc.get("image") or {}).get("tag", "")).strip() == "latest":
                issues.append(f"{rel(values, root)}: image.tag is latest")
            if helm:
                proc = _run(
                    [
                        helm,
                        "template",
                        app,
                        str(chart),
                        "-f",
                        str(values),
                        "--set",
                        "image.tag=0000000",
                        "--set",
                        "batch.enabled=true",
                    ]
                )
                if proc.returncode:
                    issues.append(f"{app}/{env}: helm template failed: {proc.stderr.strip()[:300]}")
                    continue
                docs = [d for d in yaml.safe_load_all(proc.stdout) if d]
                issues += _contract_issues(docs, f"{app}/{env}")
        if not helm:
            text = "\n".join(p.read_text(encoding="utf-8") for p in sorted((chart / "templates").glob("*")))
            for needle in (
                "runAsNonRoot: true",
                "readOnlyRootFilesystem: true",
                "allowPrivilegeEscalation: false",
                'drop: ["ALL"]',
                "RuntimeDefault",
                "readinessProbe",
                "livenessProbe",
                "automountServiceAccountToken: false",
                "kind: PodDisruptionBudget",
                "kind: NetworkPolicy",
                "alb.ingress.kubernetes.io/scheme: internal",
            ):
                if needle not in text:
                    issues.append(f"{app}: templates lack {needle!r}")
    mode = "rendered with helm" if helm else "static template scan (helm not found)"
    return issues, f"{len(apps)} chart(s) x {len(ENVS)} environments, {mode}"


# 4 argocd ------------------------------------------------------------------------------------------
def check_argocd(root: Path) -> tuple[list[str], str]:
    issues: list[str] = []
    base = root / "deploy/argocd"
    for env in ENVS:
        path = base / "clusters" / env / "workloads.yaml"
        if not path.is_file():
            continue
        name = rel(path, root)
        appsets = [d for d in load_yaml_docs(path) if d.get("kind") == "ApplicationSet"]
        if not appsets:
            issues.append(f"{name}: no ApplicationSet")
            continue
        spec = appsets[0]["spec"]
        git = next((g["git"] for g in spec.get("generators", []) if "git" in g), None)
        paths = [f.get("path") for f in (git or {}).get("files", [])]
        if f"deploy/{env}/apps/*/values.yaml" not in paths:
            issues.append(f"{name}: generator must use git files deploy/{env}/apps/*/values.yaml")
        if git and git.get("revision") != "main":
            issues.append(f"{name}: generator revision must be main")
        tspec = spec["template"]["spec"]
        if tspec.get("project") in (None, "default"):
            issues.append(f"{name}: template uses the default project")
        auto = (tspec.get("syncPolicy") or {}).get("automated")
        if env == "prod" and auto is not None:
            issues.append(f"{name}: prod must sync manually (remove syncPolicy.automated)")
        if env != "prod" and not (auto and auto.get("prune") and auto.get("selfHeal")):
            issues.append(f"{name}: {env} needs automated sync with prune and selfHeal")
    for path in sorted((base / "projects").glob("*.yaml")):
        for d in load_yaml_docs(path):
            if d.get("kind") == "AppProject" and "*" in (d["spec"].get("sourceRepos") or []):
                issues.append(f"{rel(path, root)}: sourceRepos allows '*'")
    return issues, f"{len(ENVS)} environment(s); prod manual sync"


# 5 terraform ---------------------------------------------------------------------------------------
def _tf_files(root: Path) -> list[Path]:
    return [p for p in sorted((root / "deploy").rglob("*.tf")) if ".terraform" not in p.parts]


def check_terraform(root: Path) -> tuple[list[str], str]:
    issues: list[str] = []
    roots = [root / "deploy" / env / "terraform" for env in ENVS if (root / "deploy" / env / "terraform").is_dir()]
    for tf in roots:
        name = rel(tf, root)
        text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(tf.glob("*.tf")))
        backend = re.search(r'backend\s+"s3"\s*\{(?P<body>[^}]*)\}', text)
        if not backend:
            issues.append(f"{name}: no S3 backend")
        else:
            body = backend.group("body")
            if not re.search(r"use_lockfile\s*=\s*true", body):
                issues.append(f"{name}: backend without use_lockfile = true")
            if not re.search(r"encrypt\s*=\s*true", body):
                issues.append(f"{name}: backend without encrypt = true")
        if not re.search(r'required_providers\s*\{[^}]*version\s*=\s*"', text, re.S):
            issues.append(f"{name}: providers without a version constraint")
        if "allowed_account_ids" not in text:
            issues.append(f"{name}: provider without allowed_account_ids")
        if not (tf / ".terraform.lock.hcl").is_file():
            issues.append(f"{name}: no .terraform.lock.hcl")
    for path in _tf_files(root):
        text = path.read_text(encoding="utf-8")
        name = rel(path, root)
        for m in re.finditer(r'^\s*source\s*=\s*"([^"]+)"', text, re.M):
            src = m.group(1)
            if src.startswith(("./", "../")) or re.fullmatch(r"[\w-]+/[\w-]+", src):  # local module or provider
                continue
            if "?ref=" not in src and not re.search(r"^\s*version\s*=", text[m.end() : m.end() + 200], re.M):
                issues.append(f"{name}: module source {src} is not version-pinned")
        if re.search(r'(password|secret)\w*\s*=\s*"[^"$]+"', text, re.I):
            issues.append(f"{name}: literal password or secret")
        if re.search(r"endpoint_public_access\s*=\s*true", text):
            issues.append(f"{name}: public EKS API endpoint")
        for block in INGRESS_RULE.finditer(text):
            if "0.0.0.0/0" in block.group("b"):
                issues.append(f"{name}: ingress rule open to 0.0.0.0/0")
    return issues, f"{len(roots)} environment root(s), {len(_tf_files(root))} .tf file(s)"


# 6 traceability ------------------------------------------------------------------------------------
def devops_files(root: Path, apps: list[str]) -> list[Path]:
    files = [p for p in (root / "deploy").rglob("*") if p.is_file() and ".terraform" not in p.parts]
    files += [p for p in (root / ".github").rglob("*") if p.is_file()]
    files += [root / "apps" / a / "Dockerfile" for a in apps if (root / "apps" / a / "Dockerfile").is_file()]
    return sorted(p for p in files if p.suffix not in {".hcl", ".png", ".zip", ".tfplan"})


def implemented(root: Path, apps: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in devops_files(root, apps):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for line in IMPLEMENTS.findall(text):
            for task in TASK.findall(line):
                found.setdefault(task, []).append(rel(path, root))
    return found


def load_waivers(root: Path, use_case: str) -> tuple[dict[str, dict[str, str]], list[str]]:
    path = root / "deploy" / "waivers" / f"{use_case}.yaml"
    if not path.is_file():
        return {}, []
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("waivers") or {}
    bad = [
        f"{rel(path, root)}: {k} needs a reason and an owner"
        for k, v in data.items()
        if not isinstance(v, dict) or not v.get("reason") or not v.get("owner")
    ]
    return data, bad


def check_traceability(
    root: Path, use_case: str, apps: list[str], plan: Path, extra: set[str]
) -> tuple[list[str], str, list[dict[str, Any]]]:
    tasks = json.loads(plan.read_text(encoding="utf-8"))["tasks"]
    required = [t for t in tasks if DEVOPS_COMPONENTS & set(t.get("components", [])) or t["id"] in extra]
    found = implemented(root, apps)
    waivers, issues = load_waivers(root, use_case)
    rows = []
    for t in required:
        files = sorted(set(found.get(t["id"], [])))
        status = "implemented" if files else "waived" if t["id"] in waivers else "missing"
        if status == "missing":
            issues.append(f"{t['id']} ({t['title']}) has no `Implements:` line in deploy/ or .github/")
        rows.append({"task": t, "files": files, "status": status, "waiver": waivers.get(t["id"])})
    unknown = sorted(set(found) - {t["id"] for t in tasks})
    issues += [f"`Implements:` names {u}, which is not in the plan" for u in unknown]
    done = sum(1 for r in rows if r["status"] == "implemented")
    waived = sum(1 for r in rows if r["status"] == "waived")
    return issues, f"{done}/{len(rows)} DevOps task(s) implemented, {waived} waived", rows


def write_traceability(root: Path, use_case: str, rows: list[dict[str, Any]]) -> Path:
    out = root / "deploy" / f"TRACEABILITY-{use_case}.md"
    lines = [
        f"# Delivery traceability: {use_case}",
        "",
        "Generated by `check_devops.py --write-traceability`; do not edit by hand.",
        "Plan tasks whose components include `infra` or `ci`, and the delivery files that implement them.",
        "",
        "| Task | Title | Status | Files |",
        "|------|-------|--------|-------|",
    ]
    for r in rows:
        t = r["task"]
        files = "<br>".join(f"`{f}`" for f in r["files"]) or (r["waiver"] or {}).get("reason", "")
        lines.append(f"| {t['id']} | {t['title']} | {r['status']} | {files} |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# tools ---------------------------------------------------------------------------------------------
def run_tools(root: Path, apps: list[str]) -> tuple[list[str], str]:
    issues: list[str] = []
    ran: list[str] = []
    tf = tool("terraform")
    if tf:
        ran.append("terraform")
        r = _run([tf, "fmt", "-recursive", "-check", "deploy"], root)
        if r.returncode:
            issues.append(f"terraform fmt: {r.stdout.strip() or r.stderr.strip()}")
        for d in [*(root / "deploy" / e / "terraform" for e in ENVS), root / "deploy/terraform/bootstrap"]:
            if not d.is_dir():
                continue
            r = _run([tf, "init", "-backend=false", "-input=false", "-no-color"], d)
            r = r if r.returncode else _run([tf, "validate", "-no-color"], d)
            if r.returncode:
                issues.append(f"terraform {rel(d, root)}: {(r.stderr or r.stdout).strip()[:400]}")
    helm = tool("helm")
    if helm:
        ran.append("helm lint")
        for app in apps:
            chart = root / "deploy/charts" / app
            if chart.is_dir():
                r = _run(
                    [
                        helm,
                        "lint",
                        str(chart),
                        "--set",
                        "image.repository=r",
                        "--set",
                        "image.tag=0000000",
                        "--set",
                        "ingress.host=h",
                        "--set",
                        "ingress.certificateArn=a",
                    ]
                )
                if r.returncode:
                    issues.append(f"helm lint {app}: {r.stdout.strip()[-400:]}")
    lint = tool("actionlint")
    if lint:
        ran.append("actionlint")
        r = _run([lint, "-color=false"], root)
        if r.returncode:
            issues.append(f"actionlint: {r.stdout.strip()[:800]}")
    return issues, ", ".join(ran) or "no tools found (set TERRAFORM, HELM, ACTIONLINT or PATH)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument("--use-case", help="app / use-case name (apps/<name>, docs/use-cases/<name>)")
    target.add_argument("--all-apps", action="store_true", help="every app with a Dockerfile; skips traceability")
    ap.add_argument("--plan", type=Path, help="default: docs/use-cases/<use-case>/plan/work-items.json")
    ap.add_argument("--tasks", default="", help="extra task IDs to require, comma-separated")
    ap.add_argument("--run-tools", action="store_true", help="also run terraform, helm lint and actionlint")
    ap.add_argument("--write-traceability", action="store_true")
    args = ap.parse_args(argv)
    root = args.repo.resolve()

    apps = sorted(p.parent.name for p in (root / "apps").glob("*/Dockerfile")) if args.all_apps else [args.use_case]
    report = Report()
    report.add("1 layout", *check_layout(root, apps))
    report.add("2 workflows", *check_workflows(root))
    report.add("3 helm", *check_helm(root, apps))
    report.add("4 argocd", *check_argocd(root))
    report.add("5 terraform", *check_terraform(root))
    if args.use_case:
        plan = args.plan or root / "docs/use-cases" / args.use_case / "plan/work-items.json"
        if plan.is_file():
            extra = {t.strip() for t in args.tasks.split(",") if t.strip()}
            issues, detail, rows = check_traceability(root, args.use_case, apps, plan, extra)
            report.add("6 traceability", issues, detail)
            if args.write_traceability:
                print(f"wrote {rel(write_traceability(root, args.use_case, rows), root)}")
        else:
            report.add("6 traceability", [f"plan not found: {plan}"], "")
    if args.run_tools:
        report.add("7 tools", *run_tools(root, apps))
    return 0 if report.print() else 1


if __name__ == "__main__":
    sys.exit(main())
