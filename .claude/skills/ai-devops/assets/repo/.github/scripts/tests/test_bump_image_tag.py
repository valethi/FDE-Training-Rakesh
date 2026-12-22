"""Tests for bump_image_tag.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("bump_image_tag", Path(__file__).parents[1] / "bump_image_tag.py")
assert _spec and _spec.loader
bump = importlib.util.module_from_spec(_spec)
sys.modules["bump_image_tag"] = bump
_spec.loader.exec_module(bump)

VALUES = """# dev values
image:
  repository: 1.dkr.ecr.__REGION__.amazonaws.com/app   # account
  tag: ""
  pullPolicy: IfNotPresent

batch:
  tag: not-this-one
"""
SHA = "2a3635f0c1d2e3f4a5b6c7d8e9f00112233445566"[:40]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for env in ("dev", "test", "pre-prod", "prod"):
        d = tmp_path / "deploy" / env / "apps" / "app"
        d.mkdir(parents=True)
        (d / "values.yaml").write_text(VALUES, encoding="utf-8")
    return tmp_path


def values(root: Path, env: str) -> str:
    return (root / "deploy" / env / "apps" / "app" / "values.yaml").read_text(encoding="utf-8")


def test_sets_only_the_image_tag_line(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert bump.main(["--app", "app", "--env", "dev", "--tag", SHA, "--root", str(root)]) == 0
    text = values(root, "dev")
    assert f'  tag: "{SHA}"\n' in text
    assert "  tag: not-this-one" in text
    assert text.replace(f'"{SHA}"', '""') == VALUES
    assert "changed=true" in capsys.readouterr().out


def test_second_run_is_unchanged(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bump.main(["--app", "app", "--env", "dev", "--tag", SHA, "--root", str(root)])
    capsys.readouterr()
    assert bump.main(["--app", "app", "--env", "dev", "--tag", SHA, "--root", str(root)]) == 0
    assert "changed=false" in capsys.readouterr().out


def test_promotes_forward_from_another_environment(root: Path) -> None:
    bump.main(["--app", "app", "--env", "dev", "--tag", SHA, "--root", str(root)])
    assert bump.main(["--app", "app", "--env", "test", "--from-env", "dev", "--root", str(root)]) == 0
    assert f'"{SHA}"' in values(root, "test")


@pytest.mark.parametrize(
    "args",
    [
        ["--env", "dev", "--tag", "latest"],
        ["--env", "dev", "--tag", "v1.2.3"],
        ["--env", "staging", "--tag", SHA],
        ["--env", "dev", "--from-env", "test"],
        ["--env", "test", "--from-env", "dev"],
    ],
    ids=["latest", "semver", "unknown-env", "backwards", "empty-source-tag"],
)
def test_rejects(root: Path, args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert bump.main(["--app", "app", *args, "--root", str(root)]) == 2
    assert "error:" in capsys.readouterr().err


def test_rejects_path_tricks(root: Path) -> None:
    assert bump.main(["--app", "../app", "--env", "dev", "--tag", SHA, "--root", str(root)]) == 2


def test_digest_and_crlf_are_kept(root: Path) -> None:
    path = root / "deploy" / "dev" / "apps" / "app" / "values.yaml"
    path.write_bytes(VALUES.replace("\n", "\r\n").encode())
    digest = "sha256:" + "a" * 64
    assert bump.set_tag(path, digest) is True
    assert f'  tag: "{digest}"\r\n'.encode() in path.read_bytes()
    assert bump.read_tag(path) == digest


def test_missing_tag_line(root: Path) -> None:
    path = root / "deploy" / "dev" / "apps" / "app" / "values.yaml"
    path.write_text("image:\n  repository: x\nother: 1\n", encoding="utf-8")
    with pytest.raises(bump.BumpError):
        bump.read_tag(path)
