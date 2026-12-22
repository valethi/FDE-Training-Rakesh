"""End-to-end suite: black-box tests against a running environment.

Targets come only from the environment: ``BASE_URL`` (required), ``E2E_API_KEY`` (a client key
for the extract endpoint), ``E2E_COURSE_SET`` (folder of course invoices with ground truth, for
the live CLI acceptance run). Nothing here imports the app: the deployed system is tested
through its HTTP API and its installed command, exactly as users meet it.
"""

from __future__ import annotations

import io
from collections.abc import Iterator

import httpx
import pytest
from pypdf import PdfWriter

from common_testkit import base_url, require_env

USE_CASE = "invoice-extraction-service"


@pytest.fixture(scope="session")
def target() -> str:
    return base_url()


@pytest.fixture
def api(target: str) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=target, timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        yield client


@pytest.fixture
def api_key() -> str:
    return require_env("E2E_API_KEY")


@pytest.fixture
def one_page_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()
