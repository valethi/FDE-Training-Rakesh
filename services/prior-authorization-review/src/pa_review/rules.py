"""Rules in code: borderline classification (Q-001) and outcome derivation (FR-019a, D-004)."""

from __future__ import annotations

from collections.abc import Iterable


def evidence_map(criterion_ids: Iterable[str], record_quotes: Iterable[dict]) -> dict[str, dict[str, int]]:
    """Count supporting and contradicting record quotes per criterion."""
    counts = {cid: {"supports": 0, "contradicts": 0} for cid in criterion_ids}
    for q in record_quotes:
        cid, stance = q.get("criterion_id"), q.get("stance")
        if cid in counts and stance in ("supports", "contradicts"):
            counts[cid][stance] += 1
    return counts


def is_borderline(counts: dict[str, dict[str, int]]) -> bool:
    """Borderline (Q-001): any criterion with conflicting evidence, or a mix of supported and evidence-free criteria."""
    if any(c["supports"] and c["contradicts"] for c in counts.values()):
        return True
    supported = any(c["supports"] for c in counts.values())
    without = any(not c["supports"] and not c["contradicts"] for c in counts.values())
    return supported and without


def derive_outcome(statuses: Iterable[str]) -> str:
    """All met -> approve; any not met -> deny; otherwise (any insufficient) -> pend (FR-019a)."""
    s = list(statuses)
    if not s:
        return "pend"
    if any(x == "not_met" for x in s):
        return "deny"
    if all(x == "met" for x in s):
        return "approve"
    return "pend"
