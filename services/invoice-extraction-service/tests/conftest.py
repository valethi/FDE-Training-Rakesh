"""Offline test helpers: a scripted fake Claude client keyed by the invoice content it receives."""

from __future__ import annotations

import base64
import copy
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from invoice_extractor.claude_client import ApiFailure, CallResult, Usage
from invoice_extractor.config import PriceTable, Settings

ROOT = Path(__file__).resolve().parents[1]
TESTDATA = ROOT / "testdata"
EXPECTED = json.loads((TESTDATA / "expected.json").read_text(encoding="utf-8"))["invoices"]
TODAY = date(2026, 12, 21)


class FakeLLM:
    """Returns scripted responses per file and attempt. A script item is one of:
    dict -> a record_invoice tool call with that input; "text:..." -> plain text, no tool call;
    "refusal" / "max_tokens" -> that stop reason; ApiFailure -> raised."""

    def __init__(self, scripts: dict[str, list] | None = None, default_from_expected: bool = True):
        self.scripts = scripts or {}
        self.by_data: dict[str, str] = {}
        self.calls: list[list[dict]] = []
        self.default = {e["file"]: [e["raw"], e["raw"]] for e in EXPECTED} if default_from_expected else {}
        for e in EXPECTED:
            data = (TESTDATA / "invoices" / e["file"]).read_bytes()
            self.by_data[base64.standard_b64encode(data).decode()] = e["file"]

    def register(self, name: str, data: bytes) -> None:
        self.by_data[base64.standard_b64encode(data).decode()] = name

    def call(self, messages: list[dict]) -> CallResult:
        self.calls.append(copy.deepcopy(messages))
        name = self.by_data[messages[0]["content"][0]["source"]["data"]]
        attempt = sum(1 for m in messages if m["role"] == "assistant")
        script = self.scripts.get(name) or self.default[name]
        item = script[min(attempt, len(script) - 1)]
        usage = Usage(model="claude-sonnet-5-5", input_tokens=1800, output_tokens=350,
                      cache_read_input_tokens=0 if len(self.calls) == 1 else 900,
                      cache_creation_input_tokens=900 if len(self.calls) == 1 else 0)
        rid = f"req_fake_{len(self.calls):03d}"
        if isinstance(item, ApiFailure):
            raise item
        if item == "refusal":
            return CallResult("refusal", rid, usage, [{"type": "text", "text": ""}], refusal_category="general_harms")
        if item == "max_tokens":
            return CallResult("max_tokens", rid, usage, [{"type": "thinking", "thinking": "", "signature": "x"}])
        if isinstance(item, str) and item.startswith("text:"):
            text = item[5:]
            return CallResult("end_turn", rid, usage, [{"type": "text", "text": text}], text=text)
        tool_id = f"toolu_{len(self.calls):03d}"
        content = [{"type": "thinking", "thinking": "", "signature": "sig"},
                   {"type": "tool_use", "id": tool_id, "name": "record_invoice", "input": item}]
        return CallResult("tool_use", rid, usage, content, tool_use_id=tool_id, tool_input=copy.deepcopy(item))


def expected(file: str) -> dict:
    return next(e for e in EXPECTED if e["file"] == file)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(output_dir=tmp_path / "out")


@pytest.fixture
def prices() -> PriceTable:
    return PriceTable.load(ROOT / "config" / "prices.json")


@pytest.fixture
def good_raw() -> dict:
    return copy.deepcopy(expected("INV-1001-northwind.pdf")["raw"])


def money(v) -> Decimal:
    return Decimal(str(v))
