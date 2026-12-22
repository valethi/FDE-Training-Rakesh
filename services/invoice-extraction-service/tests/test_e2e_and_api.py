"""Offline end-to-end over the 10-invoice set (AC-022.1, AC-028.1) and the HTTP API contract (AC-030.1)."""

from __future__ import annotations

import copy
import io

from fastapi.testclient import TestClient

from invoice_extractor.api import create_app
from invoice_extractor.cli import compare, run_folder
from invoice_extractor.outputs import RunWriter
from tests.conftest import EXPECTED, TESTDATA, FakeLLM, expected


def test_full_run_8_valid_2_review(settings, prices, tmp_path) -> None:  # AC-022.1, AC-028.1
    # INV-1006 misreads a line amount on the first attempt and is fixed on the retry.
    good = expected("INV-1006-adatum.pdf")["raw"]
    bad = copy.deepcopy(good)
    bad["line_items"][0]["amount"] = 19.2
    llm = FakeLLM({"INV-1006-adatum.pdf": [bad, good]})
    writer = RunWriter(tmp_path / "out", run_id="e2e")
    out = io.StringIO()
    outcomes = run_folder(TESTDATA / "invoices", settings, llm, prices, writer, out=out)

    rows = compare(outcomes, EXPECTED)
    assert all(r["pass"] for r in rows), [r for r in rows if not r["pass"]]
    valid = writer.read("valid.jsonl")
    review = writer.read("needs_review.jsonl")
    assert len(valid) == 8 and len(review) == 2
    assert {r["source_file"] for r in review} == {"INV-1009-bad-total.pdf", "INV-1010-missing-po.pdf"}
    by_file = {r["source_file"]: r for r in review}
    assert "subtotal + tax does not equal total" in by_file["INV-1009-bad-total.pdf"]["errors"][1]["messages"][0]
    assert any("po_number is missing" in m for m in by_file["INV-1010-missing-po.pdf"]["errors"][1]["messages"])
    assert {v["source_file"]: v for v in valid}["INV-1002-fabrikam.pdf"]["invoice"]["currency"] == "EUR"

    usage = writer.read("usage.jsonl")
    assert len(usage) == 13  # 10 first attempts + retries for INV-1006, INV-1009, INV-1010
    assert all(u["request_id"] and u["input_tokens"] > 0 and u["output_tokens"] > 0 for u in usage)  # AC-026.1
    summary = (writer.dir / "summary.json").read_text()
    assert '"valid": 8' in summary and '"needs_review": 2' in summary
    printed = out.getvalue()
    assert "Cost summary" in printed and "valid 8, needs_review 2" in printed


# ---------- HTTP API ----------
KEY = "test-service-key"


def client(settings, prices, tmp_path, **kw) -> TestClient:
    llm = FakeLLM()
    app = create_app(settings=settings, llm=llm, prices=prices, api_key=KEY, writer=RunWriter(tmp_path / "out", run_id="api"), **kw)
    return TestClient(app)


def upload(c, name, data, key=KEY):
    headers = {"X-API-Key": key} if key else {}
    return c.post("/v1/invoices/extract", files={"file": (name, data)}, headers=headers)


def test_health_is_public(settings, prices, tmp_path) -> None:
    r = client(settings, prices, tmp_path).get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "model": "claude-sonnet-5-5"}


def test_extract_valid_and_needs_review(settings, prices, tmp_path) -> None:  # AC-030.1
    c = client(settings, prices, tmp_path)
    ok = upload(c, "INV-1001-northwind.pdf", (TESTDATA / "invoices" / "INV-1001-northwind.pdf").read_bytes())
    assert ok.status_code == 200 and ok.json()["status"] == "valid" and ok.json()["invoice"]["total"] == "486.00"
    review = upload(c, "INV-1010-missing-po.pdf", (TESTDATA / "invoices" / "INV-1010-missing-po.pdf").read_bytes())
    assert review.status_code == 200 and review.json()["status"] == "needs_review" and review.json()["reason"] == "validation_failed"


def test_auth_and_input_errors_are_problems(settings, prices, tmp_path) -> None:
    c = client(settings, prices, tmp_path)
    pdf = (TESTDATA / "invoices" / "INV-1001-northwind.pdf").read_bytes()
    cases = [
        (upload(c, "a.pdf", pdf, key=None), 401, "missing_api_key"),
        (upload(c, "a.pdf", pdf, key="wrong"), 401, "invalid_api_key"),
        (c.post("/v1/invoices/extract", headers={"X-API-Key": KEY}), 400, "missing_file"),
        (upload(c, "notes.txt", b"not an invoice"), 415, "unsupported_input"),
    ]
    for resp, status, code in cases:
        assert resp.status_code == status, resp.text
        assert resp.headers["content-type"].startswith("application/problem+json")
        assert resp.json()["code"] == code


def test_file_too_large(prices, tmp_path) -> None:
    from invoice_extractor.config import Settings
    small = Settings(output_dir=tmp_path / "out", max_file_bytes=2000)
    c = client(small, prices, tmp_path)
    r = upload(c, "big.png", (TESTDATA / "invoices" / "INV-1007-wingtip-scan.png").read_bytes())
    assert r.status_code == 413 and r.json()["code"] == "payload_too_large"
