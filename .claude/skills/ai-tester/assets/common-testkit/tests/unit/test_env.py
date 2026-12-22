import subprocess

import pytest

from common_testkit import env


def test_base_url_strips_trailing_slash(monkeypatch):
    monkeypatch.setenv("BASE_URL", "http://localhost:8000/")
    assert env.base_url() == "http://localhost:8000"


def test_missing_target_skips_locally(monkeypatch):
    monkeypatch.delenv("BASE_URL", raising=False)
    monkeypatch.delenv("QE_REQUIRE_TARGET", raising=False)
    with pytest.raises(pytest.skip.Exception):
        env.base_url()


def test_missing_target_fails_in_ci(monkeypatch):
    monkeypatch.delenv("BASE_URL", raising=False)
    monkeypatch.setenv("QE_REQUIRE_TARGET", "1")
    with pytest.raises(pytest.fail.Exception):
        env.base_url()


def test_docker_absent(monkeypatch):
    monkeypatch.setattr(env.shutil, "which", lambda _: None)
    assert env.docker_available() is False


@pytest.mark.parametrize(("returncode", "expected"), [(0, True), (1, False)])
def test_docker_probe_uses_docker_info(monkeypatch, returncode, expected):
    monkeypatch.setattr(env.shutil, "which", lambda _: "docker")
    monkeypatch.setattr(env.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, returncode))
    assert env.docker_available() is expected


def test_docker_probe_timeout_is_unavailable(monkeypatch):
    def boom(*a, **k):
        raise subprocess.TimeoutExpired("docker", 20)

    monkeypatch.setattr(env.shutil, "which", lambda _: "docker")
    monkeypatch.setattr(env.subprocess, "run", boom)
    assert env.docker_available() is False


def test_require_docker_skips_or_fails(monkeypatch):
    monkeypatch.setattr(env, "docker_available", lambda: False)
    monkeypatch.delenv("QE_REQUIRE_DOCKER", raising=False)
    with pytest.raises(pytest.skip.Exception):
        env.require_docker()
    monkeypatch.setenv("QE_REQUIRE_DOCKER", "true")
    with pytest.raises(pytest.fail.Exception):
        env.require_docker()
    monkeypatch.setattr(env, "docker_available", lambda: True)
    env.require_docker()
