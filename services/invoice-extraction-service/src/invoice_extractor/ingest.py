"""Ingestion: detect supported files by content, not extension (FR-001, FR-002, FR-005)."""

from __future__ import annotations

import base64
import io

from pypdf import PdfReader

PDF, PNG, JPEG = "application/pdf", "image/png", "image/jpeg"


class UnsupportedInput(Exception):
    """The file is not a readable PDF, PNG or JPEG; no API call is made."""


def detect(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        try:
            PdfReader(io.BytesIO(data))
        except Exception as exc:
            raise UnsupportedInput("the PDF cannot be read") from exc
        return PDF
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    raise UnsupportedInput("only PDF, PNG and JPEG invoices are supported")


def content_block(data: bytes, max_bytes: int) -> dict:
    """A Claude content block: PDFs as `document`, scans as `image` so vision is used (FR-003)."""
    if not data:
        raise UnsupportedInput("the file is empty")
    if len(data) > max_bytes:
        raise UnsupportedInput(f"the file is larger than {max_bytes} bytes")
    media_type = detect(data)
    b64 = base64.standard_b64encode(data).decode("ascii")
    kind = "document" if media_type == PDF else "image"
    return {"type": kind, "source": {"type": "base64", "media_type": media_type, "data": b64}}
