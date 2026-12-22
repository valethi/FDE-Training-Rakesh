"""Prompt registry: versions in Git, staged rollout, release gate and rollback (FR-027 – FR-032, BR-004).

Layout:
  prompts/registry.json                      stable / candidate / rollout_percent / version metadata / history
  prompts/<name>/CHANGELOG.md                one "## <version>" section per version
  prompts/<name>/<version>/prompt.md         template with {{variables}}
  prompts/<name>/<version>/examples.md       optional few-shot block appended to the template
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

PROMPT_NAMES = ("policy_subagent", "records_subagent", "decision", "thread", "compaction")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_VAR = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


class RegistryError(ValueError):
    """A registry operation was refused (gate failure, unknown version, ...)."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def bucket(case_id: str) -> int:
    return int(hashlib.sha256(case_id.encode()).hexdigest(), 16) % 100


class Registry:
    def __init__(self, prompts_dir: Path):
        self.dir = Path(prompts_dir)
        self.file = self.dir / "registry.json"
        self.data = json.loads(self.file.read_text(encoding="utf-8"))

    def save(self) -> None:
        self.file.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")

    def entry(self, name: str) -> dict:
        if name not in self.data["prompts"]:
            raise RegistryError(f"unknown prompt {name!r}")
        return self.data["prompts"][name]

    # ---------- serving ----------
    def resolve(self, name: str, case_id: str, overrides: dict[str, str] | None = None) -> str:
        if overrides and name in overrides:
            return overrides[name]
        e = self.entry(name)
        if e.get("candidate") and bucket(case_id) < e.get("rollout_percent", 0):
            return e["candidate"]
        return e["stable"]

    def text(self, name: str, version: str) -> str:
        folder = self.dir / name / version
        if not (folder / "prompt.md").exists():
            raise RegistryError(f"{name} {version} has no prompt.md")
        text = (folder / "prompt.md").read_text(encoding="utf-8")
        if (folder / "examples.md").exists():
            text += "\n\n" + (folder / "examples.md").read_text(encoding="utf-8")
        return text

    def render(self, name: str, version: str, variables: dict[str, str]) -> str:
        template = self.text(name, version)

        def sub(m: re.Match) -> str:
            key = m.group(1)
            if key not in variables:
                raise RegistryError(f"{name} {version} needs variable {{{{{key}}}}}")
            return str(variables[key])

        return _VAR.sub(sub, template)

    def stable_versions(self) -> dict[str, str]:
        return {n: e["stable"] for n, e in self.data["prompts"].items()}

    # ---------- change control ----------
    def add_version(self, name: str, version: str, author: str) -> None:
        if not SEMVER.match(version):
            raise RegistryError("versions follow SemVer MAJOR.MINOR.PATCH (FR-028)")
        if not (self.dir / name / version / "prompt.md").exists():
            raise RegistryError(f"create prompts/{name}/{version}/prompt.md first")
        e = self.entry(name)
        if version in e["versions"]:
            raise RegistryError(f"{name} {version} already exists")
        e["versions"][version] = {"author": author, "approver": None, "pass_rate": None, "consistency": None,
                                  "released_at": None}
        self._log(name, "added", version, author)
        self.save()

    def release(self, name: str, version: str, approver: str, eval_results: dict,
                pass_threshold: float, consistency_threshold: float) -> None:
        """The gate (FR-029, FR-030): passing evals on this version, a CHANGELOG entry, approver != author."""
        e = self.entry(name)
        meta = e["versions"].get(version)
        if meta is None:
            raise RegistryError(f"{name} {version} is not registered; run `pa-review registry add` first")
        if approver == meta["author"]:
            raise RegistryError(f"blocked: {approver} wrote {name} {version} and cannot approve it (FR-030)")
        changelog = (self.dir / name / "CHANGELOG.md")
        if not changelog.exists() or f"## {version}" not in changelog.read_text(encoding="utf-8"):
            raise RegistryError(f"blocked: prompts/{name}/CHANGELOG.md has no '## {version}' entry")
        if eval_results.get("prompt_versions", {}).get(name) != version:
            raise RegistryError(f"blocked: the eval results are not for {name} {version}")
        pass_rate = float(eval_results.get("pass_rate", 0))
        consistency = float(eval_results.get("consistency", 0))
        if pass_rate < pass_threshold or consistency < consistency_threshold:
            raise RegistryError(f"blocked: pass rate {pass_rate:.0%} / consistency {consistency:.0%} below the "
                                f"threshold {pass_threshold:.0%} / {consistency_threshold:.0%} (FR-029)")
        meta.update(approver=approver, pass_rate=pass_rate, consistency=consistency, released_at=_now())
        e["candidate"], e["rollout_percent"] = version, 5
        self._log(name, "released at 5%", version, approver)
        self.save()

    def promote(self, name: str, percent: int, actor: str) -> None:
        e = self.entry(name)
        if not e.get("candidate"):
            raise RegistryError(f"{name} has no candidate to promote")
        if percent not in (50, 100):
            raise RegistryError("promote to 50 or 100 (staged rollout 5 -> 50 -> 100, FR-031)")
        if percent == 100:
            e["stable"], e["candidate"], e["rollout_percent"] = e["candidate"], None, 0
            self._log(name, "promoted to stable", e["stable"], actor)
        else:
            e["rollout_percent"] = percent
            self._log(name, f"rollout {percent}%", e["candidate"], actor)
        self.save()

    def rollback(self, name: str, actor: str) -> str:
        """Serve the last good released version again, with no code change (FR-032, AC-032.1)."""
        e = self.entry(name)
        current = e["stable"]
        if e.get("candidate"):
            target = current  # a candidate is live: cancel it, the stable version is the last good one
            current = e["candidate"]
        else:
            def key(v: str) -> tuple[int, ...]:
                return tuple(int(x) for x in v.split("."))
            older = sorted((v for v, m in e["versions"].items() if m.get("approver") and key(v) < key(current)), key=key)
            if not older:
                raise RegistryError(f"{name} has no earlier released version to roll back to")
            target = older[-1]
        e["stable"], e["candidate"], e["rollout_percent"] = target, None, 0
        self._log(name, f"rollback from {current}", target, actor)
        self.save()
        return target

    def _log(self, name: str, action: str, version: str, actor: str) -> None:
        self.data.setdefault("history", []).append({"at": _now(), "prompt": name, "action": action, "version": version, "actor": actor})
