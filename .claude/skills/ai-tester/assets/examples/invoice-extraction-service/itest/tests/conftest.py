"""Fixtures for the integration suite: Testcontainers for the Claude stub (WireMock) and AWS (LocalStack).

The app runs in-process against real HTTP: ``ANTHROPIC_BASE_URL`` points the Anthropic SDK at
WireMock, so request building, headers, SDK retries and response parsing are exercised exactly
as in production, without a live key or spend. Image tags are pinned; Dependabot (docker
ecosystem) or a deliberate PR moves them.
"""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from pypdf import PdfWriter
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from common_testkit import require_docker

USE_CASE = "invoice-extraction-service"
WIREMOCK_IMAGE = "wiremock/wiremock:3.13.0"
LOCALSTACK_IMAGE = "localstack/localstack:4.4"
STUBS = Path(__file__).parent / "stubs"
FAKE_KEY = "sk-ant-itest-not-a-real-key-000000"  # pragma: allowlist secret


class ClaudeStub:
    """WireMock admin client: queue Messages API responses and read what the app sent."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url
        self._admin = httpx.Client(base_url=f"{base_url}/__admin", timeout=10)

    def reset(self) -> None:
        self._admin.post("/reset").raise_for_status()

    def respond(self, *bodies: dict[str, Any], status: int = 200, delay_ms: int = 0) -> None:
        """Serve ``bodies`` in order for POST /v1/messages (the last one repeats), optionally delayed."""
        for i, body in enumerate(bodies):
            mapping: dict[str, Any] = {
                "request": {"method": "POST", "urlPath": "/v1/messages"},
                "response": {
                    "status": status,
                    "jsonBody": body,
                    "headers": {"Content-Type": "application/json"},
                    "fixedDelayMilliseconds": delay_ms,
                },
            }
            if len(bodies) > 1:
                mapping |= {
                    "scenarioName": "sequence",
                    "requiredScenarioState": "Started" if i == 0 else f"call-{i}",
                }
                if i < len(bodies) - 1:
                    mapping["newScenarioState"] = f"call-{i + 1}"
            self._admin.post("/mappings", json=mapping).raise_for_status()

    def fail(self, status: int, error_type: str) -> None:
        self.respond({"type": "error", "error": {"type": error_type, "message": "stubbed failure"}}, status=status)

    def requests(self) -> list[dict[str, Any]]:
        """Messages API requests received, oldest first, with parsed JSON bodies."""
        journal = self._admin.get("/requests").raise_for_status().json()["requests"]
        calls = [r["request"] for r in journal if r["request"]["url"].startswith("/v1/messages")]
        for call in calls:
            call["json"] = json.loads(call["body"])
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
def fake_key() -> str:
    return FAKE_KEY


@pytest.fixture
def claude(wiremock: str, monkeypatch: pytest.MonkeyPatch) -> ClaudeStub:
    stub = ClaudeStub(wiremock)
    stub.reset()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", wiremock)
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    return stub


@pytest.fixture(scope="session")
def localstack() -> Iterator[DockerContainer]:
    require_docker()
    container = (
        DockerContainer(LOCALSTACK_IMAGE)
        .with_env("SERVICES", "s3")
        .with_exposed_ports(4566)
        .waiting_for(HttpWaitStrategy(4566, "/_localstack/health").for_status_code(200))
    )
    with container:
        yield container


def message(content: list[dict[str, Any]], stop_reason: str = "tool_use", **extra: Any) -> dict[str, Any]:
    body = {
        "id": "msg_itest",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 4000, "output_tokens": 500},
    }
    return body | extra


@pytest.fixture
def tool_reply() -> Any:
    def build(**overrides: Any) -> dict[str, Any]:
        invoice = json.loads((STUBS / "valid-invoice.json").read_text(encoding="utf-8")) | overrides
        return message([{"type": "tool_use", "id": "toolu_1", "name": "record_invoice", "input": invoice}])

    return build


@pytest.fixture
def plain_reply() -> Any:
    return message


@pytest.fixture
def invoice_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "in"
    folder.mkdir()
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    (folder / "acme-native.pdf").write_bytes(buf.getvalue())
    (folder / "scan.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 256)
    return folder
