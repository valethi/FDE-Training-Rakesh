"""Environment guards: targets come from environment variables, never from code.

Locally a missing target or Docker skips the suite with a clear reason. In CI the workflow
sets ``QE_REQUIRE_TARGET=1`` / ``QE_REQUIRE_DOCKER=1`` so the same condition fails the job
instead of passing silently with everything skipped.
"""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest


def _strict(flag: str) -> bool:
    return os.environ.get(flag, "").lower() in {"1", "true", "yes"}


def require_env(name: str) -> str:
    """Value of ``name``; skips (or fails when ``QE_REQUIRE_TARGET`` is set) if it is unset."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    message = f"{name} is not set"
    if _strict("QE_REQUIRE_TARGET"):
        pytest.fail(message, pytrace=False)
    pytest.skip(message)


def base_url() -> str:
    """The environment under test, without a trailing slash (``BASE_URL``)."""
    return require_env("BASE_URL").rstrip("/")


def docker_available() -> bool:
    """True when a Docker daemon answers ``docker info``."""
    docker = shutil.which("docker")
    if docker is None:
        return False
    try:
        result = subprocess.run([docker, "info"], capture_output=True, timeout=20, check=False)  # noqa: S603
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def require_docker() -> None:
    """Skip without Docker; fail instead when ``QE_REQUIRE_DOCKER`` is set (CI)."""
    if docker_available():
        return
    if _strict("QE_REQUIRE_DOCKER"):
        pytest.fail("Docker is required (QE_REQUIRE_DOCKER is set) but not available", pytrace=False)
    pytest.skip("Docker is not available")
