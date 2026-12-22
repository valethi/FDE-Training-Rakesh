"""Quote verification and decision validation (FR-008, FR-012, FR-018, FR-020, BR-002)."""

from __future__ import annotations

import re

_QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"})


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_QUOTES)).strip().lower()


def is_verbatim(quote: str, source: str) -> bool:
    q = normalise(quote).strip(" .\"'")
    return bool(q) and q in normalise(source)


def validate_decision(decision: dict, criteria: dict[str, str], quotes: dict[str, dict]) -> list[str]:
    """Return validation errors for a decision output. An empty list means valid.

    - every criterion is assessed exactly once, and nothing else;
    - every cited quote ID exists (AC-020.1);
    - `met` cites a supporting record quote for that criterion, `not_met` a contradicting one (AC-018.1).
    """
    errors: list[str] = []
    seen: dict[str, int] = {}
    for a in decision.get("assessments", []):
        cid = a.get("criterion_id")
        seen[cid] = seen.get(cid, 0) + 1
        if cid not in criteria:
            errors.append(f"assessment for unknown criterion {cid}")
            continue
        unknown = [q for q in a.get("quote_ids", []) if q not in quotes]
        if unknown:
            errors.append(f"{cid} cites unknown quote ID(s) {', '.join(unknown)}")
        cited = [quotes[q] for q in a.get("quote_ids", []) if q in quotes]
        record = [q for q in cited if q["kind"] == "record" and q["criterion_id"] == cid]
        if a.get("status") == "met" and not any(q["stance"] == "supports" for q in record):
            errors.append(f"{cid} is marked met without a supporting record quote")
        if a.get("status") == "not_met" and not any(q["stance"] == "contradicts" for q in record):
            errors.append(f"{cid} is marked not met without a contradicting record quote")
    for cid in criteria:
        if seen.get(cid, 0) == 0:
            errors.append(f"criterion {cid} was not assessed")
        elif seen[cid] > 1:
            errors.append(f"criterion {cid} was assessed more than once")
    return errors
