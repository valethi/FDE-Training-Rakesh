"""Integration fixtures: Testcontainers for HTTP stubs (WireMock), AWS (LocalStack) and Postgres.

The app runs in-process; its outbound calls go to containers through the runtime-contract
overrides (``<API>_BASE_URL``, ``AWS_ENDPOINT_URL``, database URL). Image tags are pinned and
moved deliberately (Dependabot or a PR). Without Docker the suite skips locally and fails in CI
(``QE_REQUIRE_DOCKER=1``).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy, LogMessageWaitStrategy

from common_testkit import require_docker

WIREMOCK_IMAGE = "wiremock/wiremock:3.13.0"
LOCALSTACK_IMAGE = "localstack/localstack:4.4"
POSTGRES_IMAGE = "postgres:17.5"


class StubServer:
    """WireMock admin client: register responses and read the requests the app sent."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url
        self._admin = httpx.Client(base_url=f"{base_url}/__admin", timeout=10)

    def reset(self) -> None:
        self._admin.post("/reset").raise_for_status()

    def respond(self, method: str, path: str, body: dict[str, Any], status: int = 200, delay_ms: int = 0) -> None:
        mapping = {
            "request": {"method": method, "urlPath": path},
            "response": {
                "status": status,
                "jsonBody": body,
                "headers": {"Content-Type": "application/json"},
                "fixedDelayMilliseconds": delay_ms,
            },
        }
        self._admin.post("/mappings", json=mapping).raise_for_status()

    def requests(self, path_prefix: str = "/") -> list[dict[str, Any]]:
        journal = self._admin.get("/requests").raise_for_status().json()["requests"]
        calls = [r["request"] for r in journal if r["request"]["url"].startswith(path_prefix)]
        for call in calls:
            call["json"] = json.loads(call["body"]) if call.get("body") else None
        return list(reversed(calls))


@pytest.fixture(scope="session")
def wiremock() -> Iterator[str]:
    require_docker()
    container = (
        DockerContainer(WIREMOCK_IMAGE)
        .with_exposed_ports(8080)
        .waiting_for(HttpWaitStrategy(8080, "/__admin/health").for_status_code(200))
    )
    with container:
        yield f"http://{container.get_container_host_ip()}:{container.get_exposed_port(8080)}"


@pytest.fixture
def stub(wiremock: str) -> StubServer:
    server = StubServer(wiremock)
    server.reset()
    return server


@pytest.fixture(scope="session")
def localstack() -> Iterator[DockerContainer]:
    require_docker()
    container = (
        DockerContainer(LOCALSTACK_IMAGE)
        .with_env("SERVICES", "s3,sqs,secretsmanager")
        .with_exposed_ports(4566)
        .waiting_for(HttpWaitStrategy(4566, "/_localstack/health").for_status_code(200))
    )
    with container:
        yield container


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    require_docker()
    container = (
        DockerContainer(POSTGRES_IMAGE)
        .with_env("POSTGRES_PASSWORD", "itest")
        .with_env("POSTGRES_DB", "itest")
        .with_exposed_ports(5432)
        .waiting_for(LogMessageWaitStrategy("database system is ready to accept connections"))
    )
    with container:
        host, port = container.get_container_host_ip(), container.get_exposed_port(5432)
        yield f"postgresql://postgres:itest@{host}:{port}/itest"
