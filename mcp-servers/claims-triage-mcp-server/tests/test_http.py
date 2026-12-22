"""Streamable HTTP endpoint and hardening (T-010, T-023; AC-003.1, AC-033.1, NFR-006, NFR-007, NFR-010)."""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from starlette.testclient import TestClient

from claims_triage_mcp.http_app import build_http_app
from claims_triage_mcp.server import build_server
from tests.conftest import DEV_KEYS

HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


def rpc(method: str, params: dict | None = None, id_: int = 1) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}})


@pytest.fixture
def http(make_state) -> Iterator:
    def open_client(**overrides) -> TestClient:
        state = make_state(transport="http", **overrides)
        return TestClient(build_http_app(build_server(state), state))
    return open_client


def tool_call(client: TestClient, key: str, name: str, args: dict) -> dict:
    r = client.post("/mcp", content=rpc("tools/call", {"name": name, "arguments": args}),
                    headers={**HEADERS, "X-API-Key": key})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_is_public(http) -> None:  # NFR-010
    with http() as c:
        r = c.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


@pytest.mark.parametrize("key,code", [(None, "missing_api_key"), ("nope", "invalid_api_key")])
def test_missing_or_invalid_key_401(http, key, code) -> None:  # AC-033.1
    headers = dict(HEADERS) if key is None else {**HEADERS, "X-API-Key": key}
    with http() as c:
        r = c.post("/mcp", content=rpc("tools/list"), headers=headers)
    assert r.status_code == 401 and r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["code"] == code and body["status"] == 401 and "claim" not in r.text.lower()


def test_tool_call_uses_header_identity(http) -> None:  # AC-003.1, FR-032, FR-034
    with http() as c:
        marine = tool_call(c, DEV_KEYS["u-adj-mar"], "get_claim", {"claim_id": "CLM-20946"})
        blocked = tool_call(c, DEV_KEYS["u-adj-mar"], "get_claim", {"claim_id": "CLM-20931"})
        prop = tool_call(c, DEV_KEYS["u-adj-prop"], "get_claim", {"claim_id": "CLM-20931"})
    assert marine["result"]["isError"] is False and marine["result"]["structuredContent"]["lob"] == "marine"
    assert blocked["result"]["structuredContent"]["error"]["code"] == "not_found"
    assert prop["result"]["structuredContent"]["claimant"]["ssn_tax_id"] == "***-**-4821"


def test_write_by_read_only_key_forbidden(http) -> None:
    with http() as c:
        out = tool_call(c, DEV_KEYS["u-ro-prop"], "route_claim",
                        {"claim_id": "CLM-20931", "queue": "PROP-COMPLEX", "rationale": "Large loss, complex queue."})
    assert out["result"]["structuredContent"]["error"]["code"] == "forbidden"


def test_initialize_and_tools_list(http) -> None:
    with http() as c:
        init = c.post("/mcp", headers={**HEADERS, "X-API-Key": DEV_KEYS["u-adj-prop"]}, content=rpc(
            "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "1"}}))
        listed = c.post("/mcp", headers={**HEADERS, "X-API-Key": DEV_KEYS["u-adj-prop"]}, content=rpc("tools/list"))
    assert init.status_code == 200 and init.json()["result"]["serverInfo"]["name"] == "claims-triage"
    assert len(listed.json()["result"]["tools"]) == 8
    assert "x-request-id" in listed.headers


def test_origin_not_allowed_403(http) -> None:  # NFR-006
    with http(allowed_origins=("http://localhost:6274",)) as c:
        bad = c.post("/mcp", content=rpc("tools/list"),
                     headers={**HEADERS, "X-API-Key": DEV_KEYS["u-adj-prop"], "Origin": "https://evil.example"})
        good = c.post("/mcp", content=rpc("tools/list"),
                      headers={**HEADERS, "X-API-Key": DEV_KEYS["u-adj-prop"], "Origin": "http://localhost:6274"})
    assert bad.status_code == 403 and bad.json()["code"] == "origin_not_allowed"
    assert good.status_code == 200


@pytest.mark.parametrize("headers,body,status,code", [
    ({"Content-Type": "text/plain", "Accept": HEADERS["Accept"]}, rpc("tools/list"), 415, "unsupported_media_type"),
    ({"Content-Type": "application/json", "Accept": "application/json"}, rpc("tools/list"), 406, "not_acceptable"),
    (HEADERS, "{not json", 400, "invalid_json"),
    (HEADERS, json.dumps({"hello": "world"}), 400, "invalid_json"),
    (HEADERS, json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "pad": "x" * 2000}), 413,
     "payload_too_large"),
])
def test_request_hardening(http, headers, body, status, code) -> None:
    with http(max_body_bytes=1024) as c:
        r = c.post("/mcp", content=body, headers={**headers, "X-API-Key": DEV_KEYS["u-adj-prop"]})
    assert r.status_code == status and r.json()["code"] == code
    assert r.headers["content-type"].startswith("application/problem+json")


def test_rate_limit_429(http) -> None:  # NFR-007
    with http(rate_limit_per_min=2) as c:
        codes = [c.post("/mcp", content=rpc("tools/list"),
                        headers={**HEADERS, "X-API-Key": DEV_KEYS["u-adj-prop"]}) for _ in range(3)]
    assert [r.status_code for r in codes] == [200, 200, 429]
    assert codes[2].json()["code"] == "rate_limited" and int(codes[2].headers["retry-after"]) >= 1
