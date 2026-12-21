"""Document Extractor (FR-014, FR-014a, FR-015, BR-009, AD-008).

Deterministic and template based: no LLM runs inside the server. Structured fields come only
from `Key: value` lines whose key belongs to the detected document type's template. All
document text is returned separately as untrusted data, with a fixed notice.
"""

from __future__ import annotations

import io
import re

from pypdf import PdfReader

from claims_triage_mcp.adapters.ports import DocumentRecord
from claims_triage_mcp.errors import ToolFailure
from claims_triage_mcp.models import DocumentExtraction, Source, UntrustedText

TEMPLATES: dict[str, tuple[str, list[str]]] = {
    "CLAIM FORM": ("claim_form", ["claim_id", "claimant_name", "policy_number", "loss_date", "loss_type",
                                  "amount_claimed", "description"]),
    "REPAIR INVOICE": ("repair_invoice", ["invoice_number", "vendor", "invoice_date", "claim_id", "amount",
                                          "work_description"]),
    "POLICE REPORT": ("police_report", ["report_number", "station", "incident_date", "location", "claim_id",
                                        "summary"]),
}
MAX_UNTRUSTED_CHARS = 4000
MAX_FIELD_CHARS = 300
_KV = re.compile(r"^\s*([A-Za-z][A-Za-z ]{1,40}):\s*(.+?)\s*$")


def _unsupported(document_id: str, why: str) -> ToolFailure:
    return ToolFailure(
        "unsupported_document",
        f"Document {document_id} cannot be extracted: {why}",
        "Only text-based PDFs of type claim form, repair invoice or police report are supported. "
        "Scanned documents need manual review.",
        "document_id",
    )


def pdf_text(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def extract(doc: DocumentRecord) -> DocumentExtraction:
    try:
        text = pdf_text(doc.content)
    except Exception as exc:  # malformed PDF
        raise _unsupported(doc.document_id, "the file is not a readable PDF.") from exc
    if not text:
        raise _unsupported(doc.document_id, "it contains no extractable text (image-only or scanned).")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    header = lines[0].strip().upper()
    if header not in TEMPLATES:
        raise _unsupported(doc.document_id, "the document type is not recognised.")
    doc_type, keys = TEMPLATES[header]
    fields: dict[str, str] = {}
    for ln in lines[1:]:
        m = _KV.match(ln)
        if not m:
            continue
        key = m.group(1).strip().lower().replace(" ", "_")
        if key in keys and key not in fields:
            fields[key] = m.group(2)[:MAX_FIELD_CHARS]
    return DocumentExtraction(
        document_id=doc.document_id, claim_id=doc.claim_id, doc_type=doc_type,  # type: ignore[arg-type]
        fields=fields, missing_fields=[k for k in keys if k not in fields],
        untrusted_text=UntrustedText(text=text[:MAX_UNTRUSTED_CHARS]),
        sources=[Source(tool="extract_claim_document", record_id=doc.document_id)],
    )
