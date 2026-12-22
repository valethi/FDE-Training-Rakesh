"""The pipeline against a Claude stub over real HTTP: wire format, retries, failure routing.

Plan: M1 exit criterion and test level "Integration" (section 10.1).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from invoice_extraction_service import cli

pytestmark = [pytest.mark.docker]


def _run(folder: Path, out: Path) -> int:
    return cli.main(["--input", str(folder), "--output", str(out)])


def _docs(out: Path, folder: str) -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / folder).glob("*.json"))]


@pytest.mark.covers("EXIT-M1", "T-015", "US-01", "FR-OUT-01", "FR-COST-01")
def test_pdf_and_jpeg_reach_valid_with_one_attempt_and_one_usage_line_each(
    claude, tool_reply, invoice_folder, tmp_path
):
    claude.respond(tool_reply())
    out = tmp_path / "out"
    assert _run(invoice_folder, out) == 0
    docs = _docs(out, "valid")
    assert len(docs) == 2
    assert {d["attempts"] for d in docs} == {1}
    usage_logs = list((out / "logs").glob("usage-*.jsonl"))
    assert len(usage_logs) == 1
    assert len(usage_logs[0].read_text(encoding="utf-8").splitlines()) == 2


@pytest.mark.covers("T-012", "FR-EXT-01", "FR-EXT-02", "FR-EXT-04", "SC-04", "ADR-03")
def test_request_on_the_wire_matches_the_design(claude, tool_reply, invoice_folder, tmp_path, fake_key):
    claude.respond(tool_reply())
    _run(invoice_folder, tmp_path / "out")
    pdf_call, jpeg_call = claude.requests()
    for call, block in ((pdf_call, "document"), (jpeg_call, "image")):
        body = call["json"]
        content = body["messages"][0]["content"]
        assert [c["type"] for c in content] == [block, "text"]
        assert body["tools"][0]["name"] == "record_invoice"
        assert body["tools"][0]["strict"] is True
        assert body["tool_choice"] == {"type": "auto"}
        assert body["output_config"] == {"effort": "medium"}
        assert "thinking" not in body
        assert body["fallbacks"] == "default"
        headers = {k.lower(): v for k, v in call["headers"].items()}
        assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
        assert headers["x-api-key"] == fake_key


@pytest.mark.covers("SC-09", "NFR-07", "NFR-08")
def test_api_key_and_invoice_content_never_reach_logs_or_outputs(
    claude, tool_reply, invoice_folder, tmp_path, capsys, fake_key
):
    claude.respond(tool_reply())
    out = tmp_path / "out"
    _run(invoice_folder, out)
    captured = capsys.readouterr()
    for text in (captured.out, captured.err, *(p.read_text(encoding="utf-8") for p in out.rglob("*.json*"))):
        assert fake_key not in text
    assert "GB82WEST12345698765432" not in captured.err  # bank details stay out of logs


@pytest.mark.covers("T-016", "FR-RTY-04", "SC-13", "NFR-11")
def test_upstream_outage_is_retried_by_the_sdk_then_routed_to_errors(claude, invoice_folder, tmp_path):
    claude.fail(529, "overloaded_error")
    out = tmp_path / "out"
    assert _run(invoice_folder, out) == 1
    assert len(claude.requests()) == 2 * 3  # two invoices, initial call + 2 SDK retries each
    assert [d["reasons"][0]["code"] for d in _docs(out, "errors")] == ["API_ERROR", "API_ERROR"]


@pytest.mark.covers("FR-RTY-05", "SC-04")
@pytest.mark.parametrize(
    ("stop_reason", "code"), [("refusal", "REFUSAL"), ("max_tokens", "TRUNCATED"), ("end_turn", "NO_TOOL_CALL")]
)
def test_no_tool_output_goes_to_review_with_its_reason(
    claude, plain_reply, invoice_folder, tmp_path, stop_reason, code
):
    claude.respond(plain_reply([{"type": "text", "text": "I cannot help with that."}], stop_reason=stop_reason))
    out = tmp_path / "out"
    assert _run(invoice_folder, out) == 0
    assert {d["reasons"][0]["code"] for d in _docs(out, "needs_review")} == {code}


@pytest.mark.needs_task("T-018")
@pytest.mark.covers("FR-RTY-01", "FR-RTY-02")
def test_schema_failure_is_retried_once_with_the_error_fed_back(claude, tool_reply, invoice_folder, tmp_path):
    claude.respond(tool_reply(total="1,205.00 EUR"), tool_reply())
    (invoice_folder / "scan.jpg").unlink()
    out = tmp_path / "out"
    _run(invoice_folder, out)
    (doc,) = _docs(out, "valid")
    assert doc["attempts"] == 2
    first, second = claude.requests()
    assert len(second["json"]["messages"]) > len(first["json"]["messages"])
    assert "total" in json.dumps(second["json"]["messages"][1:])


@pytest.mark.needs_task("T-017")
@pytest.mark.covers("FR-REV-01", "BR-03")
def test_total_mismatch_routes_to_review(claude, tool_reply, invoice_folder, tmp_path):
    claude.respond(tool_reply(total="1300.00"))
    out = tmp_path / "out"
    _run(invoice_folder, out)
    assert all("TOTAL_MISMATCH" in [r["code"] for r in d["reasons"]] for d in _docs(out, "needs_review"))
