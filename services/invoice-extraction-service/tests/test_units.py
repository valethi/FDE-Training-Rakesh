"""Config, logging, ingestion, request builder, response parsing and cost (T-001, T-002, T-006, T-007, T-009)."""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from invoice_extractor.claude_client import ApiFailure, ClaudeClient, Usage, build_request, first_user_message, parse_response
from invoice_extractor.config import ConfigError, PriceTable, Settings
from invoice_extractor.cost import call_cost, summarise
from invoice_extractor.ingest import UnsupportedInput, content_block, detect
from invoice_extractor.logging_setup import redact
from tests.conftest import ROOT, TESTDATA


# ---------- config and logging ----------
def test_settings_defaults() -> None:
    s = Settings.from_env({})
    assert (s.model, s.effort, s.max_tokens, s.tol) == ("claude-sonnet-5-5", "medium", 16000, Decimal("0.01"))


@pytest.mark.parametrize("env", [{"INVOICE_EFFORT": "huge"}, {"INVOICE_MAX_TOKENS": "100"}, {"INVOICE_DATE_LOCALE": "YMD"},
                                 {"INVOICE_TOL": "-1"}])
def test_settings_reject_bad_values(env) -> None:
    with pytest.raises(ConfigError):
        Settings.from_env(env)


def test_missing_price_fails_fast(tmp_path) -> None:  # AC-028.2
    prices = PriceTable.load(ROOT / "config" / "prices.json")
    with pytest.raises(ConfigError, match="No price configured"):
        prices.require("claude-unknown-9")
    bad = tmp_path / "p.json"
    bad.write_text(json.dumps({"m": {"input": "0", "output": "1", "cache_write": "1", "cache_read": "1"}}))
    with pytest.raises(ConfigError):
        PriceTable.load(bad)


def test_api_key_redaction() -> None:  # NFR-003
    assert redact("key=sk-ant-api03-ABC_def-123 done") == "key=sk-ant-[REDACTED] done"


# ---------- ingestion ----------
def test_detect_by_content() -> None:
    inv = TESTDATA / "invoices"
    assert detect((inv / "INV-1001-northwind.pdf").read_bytes()) == "application/pdf"
    assert detect((inv / "INV-1007-wingtip-scan.png").read_bytes()) == "image/png"
    assert detect((inv / "INV-1008-proseware-scan.jpg").read_bytes()) == "image/jpeg"
    for bad in (b"hello, not an invoice", b"%PDF-1.4 garbage"):
        with pytest.raises(UnsupportedInput):
            detect(bad)


def test_content_blocks() -> None:  # FR-003, AC-003.1 (request side)
    inv = TESTDATA / "invoices"
    assert content_block((inv / "INV-1001-northwind.pdf").read_bytes(), 10**7)["type"] == "document"
    block = content_block((inv / "INV-1007-wingtip-scan.png").read_bytes(), 10**7)
    assert block["type"] == "image" and block["source"]["media_type"] == "image/png"
    with pytest.raises(UnsupportedInput):
        content_block(b"", 10)
    with pytest.raises(UnsupportedInput, match="larger"):
        content_block(b"%PDF-" + b"0" * 100, 10)


# ---------- request builder (D-001, D-002, D-004, FR-031) ----------
def test_request_for_sonnet_5_5_uses_auto_strict_cache_and_fallback() -> None:
    req = build_request(Settings(), [first_user_message({"type": "document"})])
    assert req["model"] == "claude-sonnet-5-5" and req["max_tokens"] == 16000
    assert req["tool_choice"] == {"type": "auto"}
    assert req["tools"][0]["name"] == "record_invoice" and req["tools"][0]["strict"] is True
    assert req["tools"][0]["input_schema"]["additionalProperties"] is False
    assert req["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert req["output_config"] == {"effort": "medium"}
    assert req["betas"] == ["server-side-fallback-2026-07-01"] and req["fallbacks"] == "default"
    assert "thinking" not in req and "temperature" not in req


def test_request_forces_tool_on_models_that_allow_it() -> None:
    req = build_request(Settings(model="claude-sonnet-5"), [])
    assert req["tool_choice"] == {"type": "tool", "name": "record_invoice"}
    assert "fallbacks" not in req
    assert "fallbacks" not in build_request(Settings(refusal_fallback=False), [])


def test_schema_is_strict_compatible() -> None:
    schema = build_request(Settings(), [])["tools"][0]["input_schema"]
    assert set(schema["required"]) == set(schema["properties"])
    item = schema["properties"]["line_items"]["items"]
    assert set(item["required"]) == set(item["properties"]) and item["additionalProperties"] is False


# ---------- response parsing ----------
def _response(**kw):
    base = dict(content=[], stop_reason="tool_use", model="claude-sonnet-5-5", _request_id="req_1",
                usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=3, cache_creation_input_tokens=None),
                stop_details=None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_parse_tool_use_after_thinking() -> None:  # AC-009.1
    resp = _response(content=[SimpleNamespace(type="thinking", thinking=""),
                              SimpleNamespace(type="tool_use", id="toolu_1", name="record_invoice", input={"total": 1})])
    r = parse_response(resp, "claude-sonnet-5-5")
    assert r.tool_use_id == "toolu_1" and r.tool_input == {"total": 1} and r.request_id == "req_1"
    assert r.usage.cache_read_input_tokens == 3 and r.usage.cache_creation_input_tokens == 0


def test_parse_refusal_category() -> None:
    r = parse_response(_response(stop_reason="refusal", stop_details=SimpleNamespace(category="cyber")), "claude-sonnet-5-5")
    assert r.stop_reason == "refusal" and r.refusal_category == "cyber" and r.tool_input is None


class _FakeSDK:
    def __init__(self, exc=None, response=None):
        self.kwargs = None
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))
        self._exc, self._response = exc, response

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self._exc:
            raise self._exc
        return self._response


def test_client_sends_built_request_and_maps_errors() -> None:
    sdk = _FakeSDK(response=_response())
    ClaudeClient(Settings(), sdk=sdk).call([{"role": "user", "content": "x"}])
    assert sdk.kwargs["tool_choice"] == {"type": "auto"}
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.InternalServerError("overloaded", response=httpx.Response(529, request=request), body=None)
    with pytest.raises(ApiFailure, match="529"):
        ClaudeClient(Settings(), sdk=_FakeSDK(exc=err)).call([])
    with pytest.raises(ApiFailure, match="connection"):
        ClaudeClient(Settings(), sdk=_FakeSDK(exc=anthropic.APIConnectionError(request=request))).call([])


# ---------- cost ----------
def test_call_cost_uses_all_token_types(prices) -> None:
    usage = Usage("claude-sonnet-5-5", input_tokens=1_000_000, output_tokens=100_000, cache_read_input_tokens=1_000_000,
                  cache_creation_input_tokens=100_000)
    # 2.00 + 1.00 + 0.10 + 0.25
    assert call_cost(usage, prices, "claude-sonnet-5-5") == Decimal("3.35")


def test_summary_total_equals_sum_of_calls() -> None:  # AC-028.1, NFR-009
    records = [{"cost": "0.010000", "input_tokens": 1, "output_tokens": 1, "cache_read_tokens": 0, "cache_write_tokens": 0},
               {"cost": "0.020001", "input_tokens": 2, "output_tokens": 2, "cache_read_tokens": 5, "cache_write_tokens": 0}]
    outcomes = [{"status": "valid", "attempts": 1}, {"status": "needs_review", "reason": "validation_failed", "attempts": 2}]
    s = summarise(outcomes, records)
    assert s["total_cost_usd"] == "0.030001" and s["valid"] == 1 and s["needs_review"] == 1
    assert s["tokens"]["cache_read_tokens"] == 5 and s["retry_rate"] == "50.0%"
