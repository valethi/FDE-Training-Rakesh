"""PII Masker (FR-036, BR-007, NFR-008).

Release 1 masks only SSN/tax ID and bank account numbers (decision Q-005), to the last 4
characters. Field-based masking covers structured payloads; pattern masking covers free text
and log lines.
"""

from __future__ import annotations

import logging
import re
from typing import Any

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-(\d{4})\b")
_ACCOUNT_RE = re.compile(r"\b\d{4,13}(\d{4})\b")  # 8–17 digit runs
_MASKED_SSN_RE = re.compile(r"^\*\*\*-\*\*-\d{4}$")
_MASKED_ACCOUNT_RE = re.compile(r"^\*{4}[0-9A-Z]{4}$")

SSN_FIELDS = frozenset({"ssn_tax_id", "ssn", "tax_id"})
ACCOUNT_FIELDS = frozenset({"bank_account", "account_number", "iban"})


def mask_ssn(value: str | None) -> str | None:
    if value is None:
        return None
    if _MASKED_SSN_RE.match(value):
        return value
    digits = re.sub(r"\D", "", value)
    return f"***-**-{digits[-4:]}" if len(digits) >= 4 else "***-**-****"


def mask_account(value: str | None) -> str | None:
    if value is None:
        return None
    if _MASKED_ACCOUNT_RE.match(value):
        return value
    tail = re.sub(r"[^0-9A-Za-z]", "", value)[-4:].upper()
    return f"****{tail}" if len(tail) == 4 else "********"


def mask_text(text: str) -> str:
    """Mask SSN-like and long digit runs in free text."""
    text = _SSN_RE.sub(lambda m: f"***-**-{m.group(1)}", text)
    return _ACCOUNT_RE.sub(lambda m: f"****{m.group(1)}", text)


def mask_payload(obj: Any) -> Any:
    """Return a copy of a JSON-like payload with PII fields and patterns masked."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if k in SSN_FIELDS and isinstance(v, str):
                out[k] = mask_ssn(v)
            elif k in ACCOUNT_FIELDS and isinstance(v, str):
                out[k] = mask_account(v)
            else:
                out[k] = mask_payload(v)
        return out
    if isinstance(obj, list):
        return [mask_payload(v) for v in obj]
    if isinstance(obj, str):
        return mask_text(obj)
    return obj


class MaskingLogFilter(logging.Filter):
    """Masks PII in log messages and arguments before they are formatted (NFR-008)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = mask_payload(record.args)
            else:
                record.args = tuple(mask_payload(a) if isinstance(a, (str, dict, list)) else a for a in record.args)
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            record.fields = mask_payload(extra)
        return True
