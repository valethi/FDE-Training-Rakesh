"""Locust load profile for the invoice API. Run through ``test_load.py``, which sets the tags,
users and duration and checks the results against ``thresholds.yaml``.

Environment: ``NFT_API_KEY`` (client key for the extract scenario).
"""

from __future__ import annotations

import io
import os

from locust import HttpUser, between, tag, task
from pypdf import PdfWriter


def _blank_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


PDF = _blank_pdf()


class InvoiceApiUser(HttpUser):
    wait_time = between(0.5, 2.0)

    @tag("health")
    @task
    def health(self) -> None:
        self.client.get("/health", name="health")

    @tag("extract")
    @task
    def extract(self) -> None:
        headers = {"X-API-Key": os.environ.get("NFT_API_KEY", "")}
        files = {"file": ("nft.pdf", PDF, "application/pdf")}
        with self.client.post(
            "/v1/invoices/extract", files=files, headers=headers, name="extract", catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"status {response.status_code}")
