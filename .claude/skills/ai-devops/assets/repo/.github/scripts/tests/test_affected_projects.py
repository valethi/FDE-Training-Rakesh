"""Tests for affected_projects.py against a miniature mono-repo."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("affected_projects", Path(__file__).parents[1] / "affected_projects.py")
assert _spec and _spec.loader
ap = importlib.util.module_from_spec(_spec)
sys.modules["affected_projects"] = ap
_spec.loader.exec_module(ap)


def _project(root: Path, rel: str, name: str, deps: list[str] | None = None, dockerfile: bool = False) -> None:
    d = root / rel
    d.mkdir(parents=True)
    dep_list = ", ".join(f'"{x}"' for x in deps or [])
    (d / "pyproject.toml").write_text(f'[project]\nname = "{name}"\ndependencies = [{dep_list}]\n', encoding="utf-8")
    (d / "build.gradle.kts").write_text("", encoding="utf-8")
    if dockerfile:
        (d / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> object:
    _project(tmp_path, "libs/common-logging", "common-logging")
    _project(tmp_path, "libs/common-api", "common-api", ["common-logging", "fastapi>=0.115"])
    _project(tmp_path, "libs/common-testkit", "common-testkit")
    _project(tmp_path, "apps/invoices", "invoices", ["common-api>=0", "pydantic"], dockerfile=True)
    _project(tmp_path, "apps/other", "other", ["common-logging"], dockerfile=True)
    _project(tmp_path, "qe/itest/invoices", "itest-invoices", ["common-testkit"])
    _project(tmp_path, "qe/e2e/invoices", "e2e-invoices", ["common-testkit"])
    return ap.Repo.scan(tmp_path)


def outputs(repo: object, *changed: str) -> dict[str, object]:
    return {
        k: json.loads(v) if k != "check_tasks" else v for k, v in ap.affected(repo, list(changed)).outputs(repo).items()
    }


def test_app_change_selects_app_and_its_suites(repo: object) -> None:
    out = outputs(repo, "apps/invoices/src/x.py")
    assert out["projects"] == ["apps/invoices", "qe/e2e/invoices", "qe/itest/invoices"]
    assert out["apps"] == ["invoices"]
    assert out["itest"] == ["invoices"]
    assert out["devops"] is False


def test_lib_change_follows_transitive_dependents(repo: object) -> None:
    out = outputs(repo, "libs/common-logging/src/y.py")
    assert set(out["projects"]) == {
        "libs/common-logging",
        "libs/common-api",
        "apps/invoices",
        "apps/other",
        "qe/e2e/invoices",
        "qe/itest/invoices",
    }
    assert out["apps"] == ["invoices", "other"]


def test_testkit_change_selects_suites_only(repo: object) -> None:
    out = outputs(repo, "libs/common-testkit/src/t.py")
    assert set(out["projects"]) == {"libs/common-testkit", "qe/e2e/invoices", "qe/itest/invoices"}
    assert out["apps"] == []


def test_root_build_file_selects_everything(repo: object) -> None:
    out = outputs(repo, "uv.lock")
    assert out["all"] is True
    assert len(out["projects"]) == 7
    assert out["devops"] is True and out["openapi"] is True
    assert ":apps:invoices:check" in str(out["check_tasks"])


def test_devops_and_docs_flags(repo: object) -> None:
    out = outputs(repo, "deploy/dev/apps/invoices/values.yaml", "docs/use-cases/invoices/api/spec.yaml")
    assert out["projects"] == []
    assert out["python"] is False
    assert out["devops"] is True
    assert out["openapi"] is True


def test_unknown_paths_are_ignored(repo: object) -> None:
    out = outputs(repo, "README.md", "apps/unknown/x.py")
    assert out["projects"] == [] and out["devops"] is False


def test_main_all_writes_github_output(repo: object, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gh = tmp_path / "out.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh))
    assert ap.main(["--all", "--root", str(repo.root)]) == 0  # type: ignore[attr-defined]
    text = gh.read_text(encoding="utf-8")
    assert "all=true" in text and 'apps=["invoices", "other"]' in text


def test_main_zero_sha_means_everything(repo: object, capsys: pytest.CaptureFixture[str]) -> None:
    assert ap.main(["--base", "0" * 40, "--root", str(repo.root)]) == 0  # type: ignore[attr-defined]
    assert "all=true" in capsys.readouterr().out
