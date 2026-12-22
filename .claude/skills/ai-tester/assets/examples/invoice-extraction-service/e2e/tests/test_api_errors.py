"""FR-API-02/03 status codes as RFC 9457 problem details, one test per status (plan section 10.3)."""

from __future__ import annotations

import io
import zipfile
from typing import Any

import httpx
import pytest

PROBLEM = "application/problem+json"
pytestmark = [pytest.mark.needs_task("T-035", "T-037")]


def _assert_problem(response: httpx.Response, status: int) -> dict[str, Any]:
    assert response.status_code == status
    assert response.headers["content-type"].startswith(PROBLEM)
    body: dict[str, Any] = response.json()
    assert body["status"] == status
    assert "Traceback" not in response.text
    return body


@pytest.mark.covers("FR-API-03", "SC-14")
@pytest.mark.parametrize("key", [None, "not-a-valid-key"])
def test_missing_or_wrong_key_is_401(api, one_page_pdf, key):
    headers = {"X-API-Key": key} if key else {}
    response = api.post("/v1/invoices/extract", files={"file": ("a.pdf", one_page_pdf)}, headers=headers)
    _assert_problem(response, 401)


@pytest.mark.covers("FR-API-02", "FR-ING-02", "SC-01")
def test_zip_renamed_to_pdf_is_415(api, api_key):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("x.txt", "x")
    response = api.post(
        "/v1/invoices/extract", files={"file": ("invoice.pdf", buf.getvalue())}, headers={"X-API-Key": api_key}
    )
    _assert_problem(response, 415)


@pytest.mark.covers("FR-API-02", "FR-ING-03", "SC-16")
def test_oversized_upload_is_413(api, api_key):
    big = b"%PDF-1.7\n" + b"0" * (33 * 1024 * 1024)
    response = api.post("/v1/invoices/extract", files={"file": ("big.pdf", big)}, headers={"X-API-Key": api_key})
    _assert_problem(response, 413)


@pytest.mark.covers("FR-API-02")
def test_request_without_file_is_422(api, api_key):
    response = api.post("/v1/invoices/extract", data={"note": "no file"}, headers={"X-API-Key": api_key})
    _assert_problem(response, 422)
