"""Duplicate Finder (FR-011, FR-012, BR-010, AD-011).

A candidate shares the claimant or a vendor AND has a loss date within ±7 days OR an amount
within ±5%. Score = identity (claimant 0.40, vendor only 0.25) + 0.35 × date proximity
+ 0.25 × amount proximity, capped at 1. Likely duplicate when the score is ≥ 0.7.
"""

from __future__ import annotations

from datetime import date

from claims_triage_mcp.adapters.ports import ClaimRecord
from claims_triage_mcp.models import SimilarClaim

DATE_WINDOW_DAYS = 7
AMOUNT_TOLERANCE = 0.05
LIKELY_THRESHOLD = 0.7
W_CLAIMANT, W_VENDOR, W_DATE, W_AMOUNT = 0.40, 0.25, 0.35, 0.25


def score_candidate(base: ClaimRecord, other: ClaimRecord) -> SimilarClaim | None:
    same_claimant = other.claimant_id == base.claimant_id
    shared_vendors = base.vendors & other.vendors
    if not (same_claimant or shared_vendors):
        return None
    days = abs((date.fromisoformat(other.loss_date) - date.fromisoformat(base.loss_date)).days)
    a, b = float(base.total_amount), float(other.total_amount)
    pct = abs(a - b) / a if a else 1.0
    date_ok, amount_ok = days <= DATE_WINDOW_DAYS, pct <= AMOUNT_TOLERANCE
    if not (date_ok or amount_ok):
        return None
    matched: list = []
    if same_claimant:
        matched.append("claimant")
    if shared_vendors:
        matched.append("vendor")
    if date_ok:
        matched.append("loss_date")
    if amount_ok:
        matched.append("amount")
    identity = W_CLAIMANT if same_claimant else W_VENDOR
    date_prox = 1 - days / DATE_WINDOW_DAYS if date_ok else 0.0
    amount_prox = 1 - pct / AMOUNT_TOLERANCE if amount_ok else 0.0
    score = round(min(1.0, identity + W_DATE * date_prox + W_AMOUNT * amount_prox), 3)
    return SimilarClaim(
        claim_id=other.claim_id, claimant_id=other.claimant_id, loss_date=other.loss_date,
        total_amount=other.total_amount, vendor=sorted(shared_vendors)[0] if shared_vendors else None,
        matched_attributes=matched, score=score, likely_duplicate=score >= LIKELY_THRESHOLD,
    )


def rank_similar(base: ClaimRecord, pool: list[ClaimRecord]) -> list[SimilarClaim]:
    found = [s for s in (score_candidate(base, o) for o in pool) if s is not None]
    return sorted(found, key=lambda s: (-s.score, s.claim_id))
