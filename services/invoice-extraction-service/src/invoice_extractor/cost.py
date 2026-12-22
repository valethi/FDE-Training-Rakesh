"""Usage and cost meter (FR-026 – FR-028, NFR-009)."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal

from invoice_extractor.claude_client import Usage
from invoice_extractor.config import PriceTable

MILLION = Decimal(1_000_000)


def call_cost(usage: Usage, prices: PriceTable, fallback_model: str) -> Decimal:
    price = prices.get(usage.model) or prices.require(fallback_model)
    return (
        Decimal(usage.input_tokens) * price.input
        + Decimal(usage.output_tokens) * price.output
        + Decimal(usage.cache_creation_input_tokens) * price.cache_write
        + Decimal(usage.cache_read_input_tokens) * price.cache_read
    ) / MILLION


def usage_record(source_file: str, attempt: int, request_id: str | None, usage: Usage, cost: Decimal) -> dict:
    return {
        "source_file": source_file, "attempt": attempt, "model": usage.model, "request_id": request_id,
        "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
        "cache_read_tokens": usage.cache_read_input_tokens, "cache_write_tokens": usage.cache_creation_input_tokens,
        "cost": f"{cost:.6f}",
    }


def summarise(outcomes: list[dict], usage_records: list[dict]) -> dict:
    """Run summary computed from the per-call records, so it always agrees with usage.jsonl (NFR-009)."""
    counts = Counter(o["status"] for o in outcomes)
    reasons = Counter(o.get("reason") for o in outcomes if o["status"] == "needs_review")
    total = sum((Decimal(r["cost"]) for r in usage_records), Decimal(0))
    n = len(outcomes)
    tokens = {k: sum(r[k] for r in usage_records) for k in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")}
    retried = sum(1 for o in outcomes if o.get("attempts", 0) == 2)
    return {
        "invoices": n,
        "valid": counts.get("valid", 0),
        "needs_review": counts.get("needs_review", 0),
        "needs_review_by_reason": dict(reasons),
        "retry_rate": f"{(retried / n * 100) if n else 0:.1f}%",
        "api_calls": len(usage_records),
        "tokens": tokens,
        "total_cost_usd": f"{total:.6f}",
        "average_cost_per_invoice_usd": f"{(total / n) if n else Decimal(0):.6f}",
    }


def format_summary(s: dict) -> str:
    t = s["tokens"]
    lines = [
        "",
        "Cost summary",
        f"  Invoices            {s['invoices']}  (valid {s['valid']}, needs_review {s['needs_review']})",
        f"  Needs review by     {s['needs_review_by_reason'] or '-'}",
        f"  Retry rate          {s['retry_rate']}   API calls {s['api_calls']}",
        f"  Tokens              input {t['input_tokens']}, output {t['output_tokens']}, "
        f"cache read {t['cache_read_tokens']}, cache write {t['cache_write_tokens']}",
        f"  Total cost          ${s['total_cost_usd']}",
        f"  Average / invoice   ${s['average_cost_per_invoice_usd']}",
    ]
    return "\n".join(lines)
