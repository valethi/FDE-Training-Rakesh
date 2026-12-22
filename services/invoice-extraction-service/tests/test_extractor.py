"""Attempt loop, retry and routing (FR-020 – FR-025; AC-009.2, AC-020.1, AC-021.1, AC-024.1)."""

from __future__ import annotations

import copy

from invoice_extractor.claude_client import ApiFailure
from invoice_extractor.extractor import Extractor
from invoice_extractor.outputs import RunWriter
from tests.conftest import TESTDATA, TODAY, FakeLLM, expected

FILE = "INV-1001-northwind.pdf"
DATA = (TESTDATA / "invoices" / FILE).read_bytes()


def make(settings, prices, scripts, tmp_path):
    llm = FakeLLM(scripts)
    writer = RunWriter(tmp_path / "out", run_id="t")
    return Extractor(settings, llm, prices, writer, today=lambda: TODAY), llm, writer


def test_retry_then_valid(settings, prices, tmp_path) -> None:  # AC-020.1
    good = expected(FILE)["raw"]
    bad = copy.deepcopy(good)
    bad["total"] = 999
    ex, llm, writer = make(settings, prices, {FILE: [bad, good]}, tmp_path)
    out = ex.extract(FILE, DATA)
    assert out.status == "valid" and out.record["attempts"] == 2 and len(llm.calls) == 2
    retry = llm.calls[1]
    assert [m["role"] for m in retry] == ["user", "assistant", "user"]
    assert retry[1]["content"][0]["type"] == "thinking", "first response is passed back unchanged"
    tool_result = retry[2]["content"][0]
    assert tool_result["type"] == "tool_result" and tool_result["is_error"] is True
    assert tool_result["tool_use_id"] == retry[1]["content"][1]["id"]
    assert "subtotal + tax does not equal total" in tool_result["content"]
    assert len(writer.read("valid.jsonl")) == 1 and len(writer.read("usage.jsonl")) == 2


def test_two_failures_no_third_call(settings, prices, tmp_path) -> None:  # AC-021.1, AC-024.1
    bad = copy.deepcopy(expected(FILE)["raw"])
    bad["po_number"] = None
    ex, llm, writer = make(settings, prices, {FILE: [bad, bad, bad]}, tmp_path)
    out = ex.extract(FILE, DATA)
    assert len(llm.calls) == 2
    rec = out.record
    assert rec["status"] == "needs_review" and rec["reason"] == "validation_failed" and rec["attempts"] == 2
    assert [e["attempt"] for e in rec["errors"]] == [1, 2]
    assert rec["raw_response"]["po_number"] is None and rec["request_id"] == "req_fake_002"
    assert rec["source_file"] == FILE
    assert writer.read("needs_review.jsonl")[0]["reason"] == "validation_failed"


def test_no_tool_call_counts_as_failure(settings, prices, tmp_path) -> None:  # AC-009.2
    ex, llm, _ = make(settings, prices, {FILE: ["text:Here is the invoice.", expected(FILE)["raw"]]}, tmp_path)
    out = ex.extract(FILE, DATA)
    assert out.status == "valid" and out.record["attempts"] == 2
    reminder = llm.calls[1][2]["content"][0]
    assert reminder["type"] == "text" and "no record_invoice tool call" in reminder["text"]


def test_max_tokens_stop_is_a_failed_attempt(settings, prices, tmp_path) -> None:  # NFR-002
    ex, _, _ = make(settings, prices, {FILE: ["max_tokens", "max_tokens"]}, tmp_path)
    out = ex.extract(FILE, DATA)
    assert out.record["reason"] == "validation_failed"
    assert "cut off at max_tokens" in out.record["errors"][0]["messages"][0]


def test_refusal_goes_to_review(settings, prices, tmp_path) -> None:  # D-004
    ex, llm, _ = make(settings, prices, {FILE: ["refusal"]}, tmp_path)
    out = ex.extract(FILE, DATA)
    assert out.record["reason"] == "refusal" and len(llm.calls) == 1


def test_api_error_goes_to_review(settings, prices, tmp_path) -> None:  # FR-025
    ex, _, writer = make(settings, prices, {FILE: [ApiFailure("Claude API error 529: overloaded", "req_x")]}, tmp_path)
    out = ex.extract(FILE, DATA)
    assert out.record["reason"] == "api_error" and out.record["request_id"] == "req_x"
    assert writer.read("usage.jsonl") == []


def test_unsupported_input_makes_no_call(settings, prices, tmp_path) -> None:  # FR-005
    ex, llm, _ = make(settings, prices, {}, tmp_path)
    out = ex.extract("notes.txt", b"just some text")
    assert out.record["reason"] == "unsupported_input" and llm.calls == []


def test_cost_sums_all_attempts(settings, prices, tmp_path) -> None:  # FR-027
    bad = copy.deepcopy(expected(FILE)["raw"])
    bad["total"] = 1
    ex, _, _ = make(settings, prices, {FILE: [bad, bad]}, tmp_path)
    out = ex.extract(FILE, DATA)
    per_call = [float(r["cost"]) for r in out.usage_records]
    assert len(per_call) == 2 and abs(float(out.record["usage"]["cost"]) - sum(per_call)) < 1e-9
