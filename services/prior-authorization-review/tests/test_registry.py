"""Prompt registry and release gate (AC-005.1, AC-029.1, AC-030.1, AC-032.1, FR-028)."""

from __future__ import annotations

import json
import re
import shutil

import pytest

from pa_review.cli import main as cli
from pa_review.registry import PROMPT_NAMES, Registry, RegistryError, bucket

GOOD = {"pass_rate": 1.0, "consistency": 1.0}


def new_version(registry: Registry, prompts_dir, name="decision", version="1.1.0", author="prompt.owner", changelog=True):
    shutil.copytree(prompts_dir / name / "1.0.0", prompts_dir / name / version)
    if changelog:
        with (prompts_dir / name / "CHANGELOG.md").open("a", encoding="utf-8") as f:
            f.write(f"\n## {version} - 2026-12-22\n- Tighter rationale wording.\n")
    registry.add_version(name, version, author)
    return {**GOOD, "prompt_versions": {name: version}}


def test_decision_prompt_has_3_to_5_illustrative_examples_with_a_deny(registry) -> None:  # AC-005.1
    text = registry.text("decision", "1.0.0")
    examples = re.findall(r"<example>(.*?)</example>", text, re.S)
    assert 3 <= len(examples) <= 5
    assert "illustrative" in text and any('"not_met"' in e for e in examples)


def test_every_prompt_has_version_and_changelog(registry, prompts_dir) -> None:  # FR-027
    for name in PROMPT_NAMES:
        assert (prompts_dir / name / "1.0.0" / "prompt.md").exists()
        assert "## 1.0.0" in (prompts_dir / name / "CHANGELOG.md").read_text(encoding="utf-8")


def test_render_requires_all_variables(registry) -> None:
    with pytest.raises(RegistryError, match="needs variable"):
        registry.render("decision", "1.0.0", {"payer": "x"})


def test_semver_enforced(registry, prompts_dir) -> None:  # FR-028
    with pytest.raises(RegistryError, match="SemVer"):
        registry.add_version("decision", "1.1", "a")


def test_self_approval_blocked(registry, prompts_dir) -> None:  # AC-030.1
    res = new_version(registry, prompts_dir)
    with pytest.raises(RegistryError, match="cannot approve"):
        registry.release("decision", "1.1.0", "prompt.owner", res, 1.0, 1.0)


def test_low_pass_rate_blocked(registry, prompts_dir) -> None:  # AC-029.1
    res = new_version(registry, prompts_dir)
    with pytest.raises(RegistryError, match="below the threshold"):
        registry.release("decision", "1.1.0", "prompt.approver", {**res, "pass_rate": 0.83}, 1.0, 1.0)
    with pytest.raises(RegistryError, match="below the threshold"):
        registry.release("decision", "1.1.0", "prompt.approver", {**res, "consistency": 0.9}, 1.0, 1.0)


def test_missing_changelog_or_wrong_results_blocked(registry, prompts_dir) -> None:
    res = new_version(registry, prompts_dir, changelog=False)
    with pytest.raises(RegistryError, match="CHANGELOG"):
        registry.release("decision", "1.1.0", "prompt.approver", res, 1.0, 1.0)
    with (prompts_dir / "decision" / "CHANGELOG.md").open("a") as f:
        f.write("\n## 1.1.0\n- x\n")
    with pytest.raises(RegistryError, match=r"not for decision 1\.1\.0"):
        registry.release("decision", "1.1.0", "prompt.approver", {**GOOD, "prompt_versions": {"decision": "1.0.0"}}, 1.0, 1.0)


def test_release_promote_and_rollback(registry, prompts_dir) -> None:  # FR-031, FR-032, AC-032.1
    res = new_version(registry, prompts_dir)
    registry.release("decision", "1.1.0", "prompt.approver", res, 1.0, 1.0)
    e = registry.entry("decision")
    assert e["candidate"] == "1.1.0" and e["rollout_percent"] == 5 and e["stable"] == "1.0.0"
    share = sum(registry.resolve("decision", f"PA-20261221-{i:04d}") == "1.1.0" for i in range(2000)) / 2000
    assert 0.02 < share < 0.09
    registry.promote("decision", 50, "prompt.owner")
    registry.promote("decision", 100, "prompt.owner")
    assert e["stable"] == "1.1.0" and e["candidate"] is None
    assert registry.rollback("decision", "oncall") == "1.0.0"  # last good tagged version
    reloaded = Registry(prompts_dir)  # persisted, no code change
    assert reloaded.entry("decision")["stable"] == "1.0.0"
    actions = [h["action"] for h in reloaded.data["history"]]
    assert actions[-1] == "rollback from 1.1.0" and "promoted to stable" in actions


def test_rollback_cancels_live_candidate(registry, prompts_dir) -> None:
    res = new_version(registry, prompts_dir)
    registry.release("decision", "1.1.0", "prompt.approver", res, 1.0, 1.0)
    assert registry.rollback("decision", "oncall") == "1.0.0"
    assert registry.entry("decision")["candidate"] is None


def test_bucket_is_stable() -> None:
    assert bucket("PA-20261221-0001") == bucket("PA-20261221-0001")


def test_cli_gate(tmp_path, monkeypatch, prompts_dir) -> None:
    monkeypatch.setenv("PA_PROMPTS_DIR", str(prompts_dir))
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps({"pass_rate": 1.0, "consistency": 1.0}))
    bad.write_text(json.dumps({"pass_rate": 0.8, "consistency": 1.0}))
    assert cli(["registry", "gate", "--results", str(good)]) == 0
    assert cli(["registry", "gate", "--results", str(bad)]) == 1


def test_cli_offline_eval(tmp_path, monkeypatch, prompts_dir) -> None:  # AC-G002.1 (offline)
    monkeypatch.setenv("PA_PROMPTS_DIR", str(prompts_dir))
    out = tmp_path / "res.json"
    assert cli(["eval", "--offline", "--runs", "3", "--out", str(out)]) == 0
    res = json.loads(out.read_text())
    assert res["pass_rate"] == 1.0 and res["consistency"] == 1.0 and res["prompt_versions"]["decision"] == "1.0.0"
    assert all(r["borderline"] == r["expected_borderline"] for r in res["cases"])
