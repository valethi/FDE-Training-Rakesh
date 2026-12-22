"""Capabilities, resources, prompt, PII scan and timeouts (T-016, T-017, T-022, T-024, T-027; AC-001, AC-024 – AC-028, AC-036, AC-041)."""

from __future__ import annotations

import asyncio
import json
import time

import pytest
from mcp.shared.exceptions import MCPError

from tests.conftest import call

pytestmark = pytest.mark.anyio

TOOLS = {"get_claim", "get_policy", "check_coverage", "find_similar_claims", "get_claimant_history",
         "extract_claim_document", "route_claim", "add_adjuster_note"}
WRITE_TOOLS = {"route_claim", "add_adjuster_note"}


async def test_lists_all_capabilities(client_for) -> None:  # AC-001.1
    async with client_for() as c:
        tools = (await c.list_tools()).tools
        resources = (await c.list_resources()).resources
        templates = (await c.list_resource_templates()).resource_templates
        prompts = (await c.list_prompts()).prompts
    assert {t.name for t in tools} == TOOLS
    assert {str(r.uri) for r in resources} == {"claims://queues", "claims://fraud-indicators"}
    assert [t.uri_template for t in templates] == ["policy://{number}"]
    assert [p.name for p in prompts] == ["triage_claim"]


async def test_no_payment_tools(client_for) -> None:  # AC-024.1, FR-024
    async with client_for() as c:
        names = {t.name for t in (await c.list_tools()).tools}
    assert names == TOOLS
    assert not any(w in n for n in names for w in ("approve", "deny", "pay", "settle"))


async def test_descriptions_annotations_and_schemas(client_for) -> None:  # AC-041.1, FR-023
    async with client_for() as c:
        tools = (await c.list_tools()).tools
    for t in tools:
        assert t.description and len(t.description) > 80, t.name
        assert t.output_schema, t.name
        assert t.annotations.read_only_hint is (t.name not in WRITE_TOOLS), t.name
        assert t.annotations.destructive_hint is False
        props = t.input_schema["properties"]
        assert all("description" in v or "anyOf" in v for v in props.values()), t.name
    route = next(t for t in tools if t.name == "route_claim")
    assert "preview" in route.description and "confirm_token" in route.description


async def test_queue_and_fraud_resources(client_for) -> None:  # AC-025.1, AC-026.1
    async with client_for() as c:
        q = json.loads((await c.read_resource("claims://queues")).contents[0].text)
        f = json.loads((await c.read_resource("claims://fraud-indicators")).contents[0].text)
    assert {x["queue_id"] for x in q["queues"]} == {"PROP-STANDARD", "PROP-COMPLEX", "LIAB-STANDARD",
                                                     "LIAB-COMPLEX", "MAR-STANDARD", "SIU-REVIEW"}
    assert all(x["routing_rules"] for x in q["queues"])
    assert len(f["indicators"]) == 6 and {x["severity"] for x in f["indicators"]} <= {"low", "medium", "high"}


async def test_policy_resource(client_for) -> None:  # FR-027, AC-027.1
    async with client_for() as c:
        p = json.loads((await c.read_resource("policy://POL-P00001")).contents[0].text)
        assert p["policy_number"] == "POL-P00001"
        with pytest.raises(MCPError, match="not_found"):
            await c.read_resource("policy://POL-999999")
        with pytest.raises(MCPError, match="not_found"):
            await c.read_resource("policy://POL-M00001")  # other line of business


async def test_triage_prompt(client_for) -> None:  # AC-028.1 (structure), AC-031.1
    async with client_for() as c:
        p = await c.get_prompt("triage_claim", {"claim_id": "CLM-20931"})
    text = p.messages[0].content.text
    for section in ("Claim summary", "Coverage check", "Duplicate check", "Risk flags", "Suggested queue"):
        assert section in text
    assert "CLM-20931" in text and "WITHOUT confirm_token" in text and "explicitly agrees" in text
    assert "untrusted_text" in text and "Cite a source" in text


async def test_pii_scan_over_every_tool_and_resource(client_for) -> None:  # AC-036.1
    async with client_for("u-sadj-all") as c:
        store = c.state.store  # type: ignore[attr-defined]
        with store.connect() as con:
            secrets = [v for r in con.execute("SELECT ssn_tax_id, bank_account FROM claimants") for v in r]
            claims = [r[0] for r in con.execute("SELECT claim_id FROM claims")]
            claimants = [r[0] for r in con.execute("SELECT claimant_id FROM claimants")]
            policies = [r[0] for r in con.execute("SELECT policy_number FROM policies")]
            docs = [r[0] for r in con.execute("SELECT document_id FROM documents")]
        outputs = []
        for cid in claims:
            for tool in ("get_claim", "check_coverage", "find_similar_claims"):
                outputs.append((await c.call_tool(tool, {"claim_id": cid})).model_dump_json())
        for clmt in claimants:
            outputs.append((await c.call_tool("get_claimant_history", {"claimant_id": clmt, "years": 20,
                                                                       "limit": 50})).model_dump_json())
        for pol in policies:
            outputs.append((await c.call_tool("get_policy", {"policy_number": pol})).model_dump_json())
        for doc in docs:
            outputs.append((await c.call_tool("extract_claim_document", {"document_id": doc})).model_dump_json())
        for uri in ("claims://queues", "claims://fraud-indicators"):
            outputs.append((await c.read_resource(uri)).model_dump_json())
    blob = "\n".join(outputs)
    leaked = [s for s in secrets if s in blob]
    assert not leaked, f"unmasked PII in responses: {len(leaked)} values"


async def test_upstream_timeout(client_for, monkeypatch) -> None:  # NFR-009
    async with client_for(adapter_timeout_s=0.2) as c:
        store = c.state.store  # type: ignore[attr-defined]
        original = store.get_claim

        def slow(claim_id):
            time.sleep(1.0)
            return original(claim_id)

        monkeypatch.setattr(store, "get_claim", slow)
        started = asyncio.get_running_loop().time()
        err, sc = await call(c, "get_claim", {"claim_id": "CLM-20931"})
        elapsed = asyncio.get_running_loop().time() - started
    assert err and sc["error"]["code"] == "upstream_unavailable" and elapsed < 0.9
