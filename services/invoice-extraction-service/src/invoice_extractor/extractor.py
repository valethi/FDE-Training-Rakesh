"""Extractor: attempt loop with exactly one retry, then routing (FR-011, FR-020 – FR-025, BR-007).

Attempt 1 -> validate -> on failure, the first response is kept unchanged as the assistant turn and the
errors go back as a `tool_result` with `is_error: true` (or a text reminder when no tool was called) ->
attempt 2 -> validate -> valid or needs_review. There is never a third call.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from invoice_extractor import rules
from invoice_extractor.claude_client import LLM, ApiFailure, CallResult, first_user_message
from invoice_extractor.config import PriceTable, Settings
from invoice_extractor.cost import call_cost, usage_record
from invoice_extractor.ingest import UnsupportedInput, content_block
from invoice_extractor.logging_setup import get_logger
from invoice_extractor.outputs import RunWriter

MAX_ATTEMPTS = 2


@dataclass
class Outcome:
    record: dict
    usage_records: list[dict] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def status(self) -> str:
        return self.record["status"]


def _retry_feedback(errors: list[str]) -> str:
    bullet = "\n".join(f"- {e}" for e in errors)
    return (
        "Validation failed:\n" + bullet + "\n\nRe-read the invoice and call record_invoice again. Correct only values you "
        "misread. If a value is not printed on the invoice, use null; never guess."
    )


class Extractor:
    def __init__(self, settings: Settings, llm: LLM, prices: PriceTable, writer: RunWriter | None = None,
                 today: Callable[[], date] = date.today):
        self.settings = settings
        self.llm = llm
        self.prices = prices
        self.writer = writer
        self.today = today
        prices.require(settings.model)  # fail fast before any call (AC-028.2)

    def _summed_usage(self, records: list[dict]) -> dict:
        return {
            "model": records[-1]["model"] if records else self.settings.model,
            "input_tokens": sum(r["input_tokens"] for r in records),
            "output_tokens": sum(r["output_tokens"] for r in records),
            "cache_read_input_tokens": sum(r["cache_read_tokens"] for r in records),
            "cache_creation_input_tokens": sum(r["cache_write_tokens"] for r in records),
            "cost": f"{sum((Decimal(r['cost']) for r in records), Decimal(0)):.6f}",
        }

    def _review(self, name: str, reason: str, attempts: int, errors: list[dict], records: list[dict],
                request_id: str | None = None, raw: object = None) -> dict:
        return {"status": "needs_review", "source_file": name, "reason": reason, "attempts": attempts,
                "errors": errors, "request_id": request_id, "raw_response": raw, "usage": self._summed_usage(records)}

    def extract(self, name: str, data: bytes) -> Outcome:
        started = time.perf_counter()
        outcome = self._extract(name, data)
        outcome.seconds = round(time.perf_counter() - started, 3)
        if self.writer:
            for r in outcome.usage_records:
                self.writer.usage(r)
            (self.writer.valid if outcome.status == "valid" else self.writer.needs_review)(outcome.record)
        log = get_logger()
        log.info("%s -> %s (attempts %s, cost $%s, %.1fs)", name, outcome.status, outcome.record.get("attempts"),
                 outcome.record["usage"]["cost"], outcome.seconds)
        return outcome

    def _extract(self, name: str, data: bytes) -> Outcome:
        records: list[dict] = []
        try:
            block = content_block(data, self.settings.max_file_bytes)
        except UnsupportedInput as exc:
            return Outcome(self._review(name, "unsupported_input", 0, [{"attempt": 0, "messages": [str(exc)]}], records))

        messages: list[dict] = [first_user_message(block)]
        errors: list[dict] = []
        last: CallResult | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                last = self.llm.call(messages)
            except ApiFailure as exc:
                errors.append({"attempt": attempt, "messages": [str(exc)]})
                return Outcome(self._review(name, "api_error", attempt, errors, records, exc.request_id), records)
            cost = call_cost(last.usage, self.prices, self.settings.model)
            records.append(usage_record(name, attempt, last.request_id, last.usage, cost))

            if last.stop_reason == "refusal":
                errors.append({"attempt": attempt, "messages": [f"request declined (category {last.refusal_category})"]})
                return Outcome(self._review(name, "refusal", attempt, errors, records, last.request_id, last.text or None), records)

            if last.stop_reason == "max_tokens":
                attempt_errors = [f"the response was cut off at max_tokens ({self.settings.max_tokens})"]
            elif last.tool_input is None:
                attempt_errors = ["no record_invoice tool call in the response"]
            else:
                invoice, attempt_errors = rules.validate(last.tool_input, tol=self.settings.tol, today=self.today(),
                                                         locale=self.settings.date_locale)
                if invoice is not None:
                    record = {"status": "valid", "source_file": name, "attempts": attempt, "invoice": invoice.to_json(),
                              "request_id": last.request_id, "usage": self._summed_usage(records)}
                    return Outcome(record, records)

            errors.append({"attempt": attempt, "messages": attempt_errors})
            if attempt == MAX_ATTEMPTS:
                break
            # Retry in the same conversation (FR-020, Q-009).
            messages.append({"role": "assistant", "content": last.assistant_content})
            if last.tool_use_id:
                messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": last.tool_use_id,
                                                              "is_error": True, "content": _retry_feedback(attempt_errors)}]})
            else:
                messages.append({"role": "user", "content": [{"type": "text", "text": _retry_feedback(attempt_errors)
                                                              + "\nAnswer only by calling the record_invoice tool."}]})

        assert last is not None
        raw = last.tool_input if last.tool_input is not None else (last.text or None)
        return Outcome(self._review(name, "validation_failed", MAX_ATTEMPTS, errors, records, last.request_id, raw), records)
