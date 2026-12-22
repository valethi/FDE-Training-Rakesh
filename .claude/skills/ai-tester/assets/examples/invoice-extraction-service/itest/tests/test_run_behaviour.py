"""Run-level behaviour over real HTTP: logging per attempt, concurrency, resume, API error mapping."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from invoice_extraction_service import cli

pytestmark = [pytest.mark.docker]


def _run(folder: Path, out: Path, *extra: str) -> int:
    return cli.main(["--input", str(folder), "--output", str(out), *extra])


@pytest.mark.covers("NFR-15", "T-005", "SC-09")
def test_one_json_log_line_per_invoice_with_trace_fields(claude, tool_reply, invoice_folder, tmp_path, capsys):
    claude.respond(tool_reply())
    _run(invoice_folder, tmp_path / "out")
    events = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
    processed = [e for e in events if e.get("event") == "invoice_processed"]
    assert len(processed) == 2
    for event in processed:
        assert {"run_id", "source_sha256", "outcome", "reason_codes", "attempt", "cost_usd", "model"} <= set(event)


@pytest.mark.needs_task("T-020")
@pytest.mark.covers("NFR-04", "T-020")
def test_invoices_run_concurrently_up_to_the_limit(claude, tool_reply, invoice_folder, tmp_path, monkeypatch):
    for i in range(2):
        (invoice_folder / f"copy-{i}.jpg").write_bytes((invoice_folder / "scan.jpg").read_bytes() + bytes([i]))
    claude.respond(tool_reply(), delay_ms=1500)
    monkeypatch.setenv("IES_CONCURRENCY", "4")
    started = time.monotonic()
    _run(invoice_folder, tmp_path / "out")
    assert time.monotonic() - started < 4 * 1.5  # 4 invoices, 1.5 s each: sequential would take >= 6 s


@pytest.mark.needs_task("T-027")
@pytest.mark.covers("FR-ING-05", "NFR-11", "T-027")
def test_rerun_skips_invoices_already_processed(claude, tool_reply, invoice_folder, tmp_path):
    claude.respond(tool_reply())
    out = tmp_path / "out"
    _run(invoice_folder, out)
    first = len(claude.requests())
    _run(invoice_folder, out)
    assert len(claude.requests()) == first
    _run(invoice_folder, out, "--force")
    assert len(claude.requests()) == 2 * first


@pytest.mark.needs_task("T-035", "T-037")
@pytest.mark.covers("FR-API-02", "EXIT-M4", "extractInvoice")
def test_api_returns_502_problem_when_claude_stays_down(claude, invoice_folder, monkeypatch):
    from fastapi.testclient import TestClient

    from invoice_extraction_service.api.app import create_app

    claude.fail(529, "overloaded_error")
    monkeypatch.setenv("IES_API_KEYS", "itest-client-key")
    client = TestClient(create_app())
    pdf = (invoice_folder / "acme-native.pdf").read_bytes()
    response = client.post(
        "/v1/invoices/extract", files={"file": ("a.pdf", pdf)}, headers={"X-API-Key": "itest-client-key"}
    )
    assert response.status_code == 502
    assert response.headers["content-type"].startswith("application/problem+json")
