"""Claims & Policy Read Service (FR-005, FR-006, FR-011, FR-013, FR-014, FR-040).

Every read checks the caller's line of business. Results are returned as models; the tool
layer masks and size-checks them.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from datetime import date

from claims_triage_mcp.adapters.cache import TTLCache
from claims_triage_mcp.adapters.ports import ClaimRecord, PolicyRecord
from claims_triage_mcp.adapters.sqlite_store import SqliteStore
from claims_triage_mcp.adapters.timeouts import run_read
from claims_triage_mcp.domain import coverage, documents, duplicates
from claims_triage_mcp.errors import ToolFailure
from claims_triage_mcp.models import (
    Claim,
    Claimant,
    ClaimantHistoryPage,
    ClaimLineItem,
    Coverage,
    CoverageResult,
    DocumentExtraction,
    FraudIndicator,
    HistoryClaim,
    Policy,
    RoutingQueue,
    SimilarClaimsPage,
    Source,
)
from claims_triage_mcp.security.auth import User
from claims_triage_mcp.security.guard import require_claim_access


def encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(f"o:{offset}".encode()).decode()


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        if not raw.startswith("o:"):
            raise ValueError
        offset = int(raw[2:])
        if offset < 0:
            raise ValueError
        return offset
    except ValueError as exc:
        raise ToolFailure("validation_error", "The cursor is not valid.",
                          "Pass next_cursor exactly as returned, or omit it to start from the first page.",
                          "cursor") from exc


def _page(items: list, limit: int, cursor: str | None) -> tuple[list, str | None]:
    start = decode_cursor(cursor)
    chunk = items[start:start + limit]
    nxt = encode_cursor(start + limit) if start + limit < len(items) else None
    return chunk, nxt


class ReadService:
    def __init__(self, store: SqliteStore, cache: TTLCache[PolicyRecord], timeout_s: float,
                 today: Callable[[], date]):
        self.store = store
        self.cache = cache
        self.timeout_s = timeout_s
        self.today = today

    async def claim_record(self, user: User, claim_id: str) -> ClaimRecord:
        rec = await run_read(self.timeout_s, self.store.get_claim, claim_id)
        return require_claim_access(user, rec, claim_id)

    async def policy_record(self, user: User, policy_number: str) -> PolicyRecord:
        rec = self.cache.get(policy_number)
        if rec is None:
            rec = await run_read(self.timeout_s, self.store.get_policy, policy_number)
            if rec is not None:
                self.cache.put(policy_number, rec)
        if rec is None or rec.lob not in user.lobs:
            raise ToolFailure("not_found", f"Policy {policy_number} was not found.",
                              "Check the policy number format POL-XXXXXX (6 letters or digits).", "policy_number")
        return rec

    async def get_claim(self, user: User, claim_id: str) -> Claim:
        rec = await self.claim_record(user, claim_id)
        clm = await run_read(self.timeout_s, self.store.get_claimant, rec.claimant_id)
        if clm is None:
            raise ToolFailure("not_found", f"Claimant {rec.claimant_id} for claim {claim_id} was not found.")
        return Claim(
            claim_id=rec.claim_id, policy_number=rec.policy_number, lob=rec.lob,  # type: ignore[arg-type]
            loss_date=rec.loss_date, loss_type=rec.loss_type or "", reported_date=rec.reported_date,
            status=rec.status, queue_id=rec.queue_id, total_amount=rec.total_amount,  # type: ignore[arg-type]
            claimant=Claimant(claimant_id=clm.claimant_id, name=clm.name, ssn_tax_id=_masked_ssn(clm.ssn_tax_id),
                              bank_account=_masked_acct(clm.bank_account), contact=clm.contact),
            line_items=[ClaimLineItem(line_id=li.line_id, description=li.description, amount=li.amount,
                                      vendor=li.vendor) for li in rec.line_items],
            document_ids=list(rec.document_ids),
            sources=[Source(tool="get_claim", record_id=rec.claim_id)],
        )

    async def get_policy(self, user: User, policy_number: str) -> Policy:
        p = await self.policy_record(user, policy_number)
        return Policy(
            policy_number=p.policy_number, insured=p.insured, lob=p.lob,  # type: ignore[arg-type]
            effective_from=p.effective_from, effective_to=p.effective_to,
            coverages=[Coverage(peril=c.peril, limit=c.limit, deductible=c.deductible) for c in p.coverages],
            exclusions=list(p.exclusions), sources=[Source(tool="get_policy", record_id=p.policy_number)],
        )

    async def check_coverage(self, user: User, claim_id: str) -> CoverageResult:
        claim = await self.claim_record(user, claim_id)
        rec = self.cache.get(claim.policy_number)
        if rec is None:
            rec = await run_read(self.timeout_s, self.store.get_policy, claim.policy_number)
            if rec is None:
                raise ToolFailure("not_found", f"Policy {claim.policy_number} for claim {claim_id} was not found.")
            self.cache.put(claim.policy_number, rec)
        return coverage.check_coverage(claim, rec)

    async def find_similar(self, user: User, claim_id: str, limit: int, cursor: str | None) -> SimilarClaimsPage:
        claim = await self.claim_record(user, claim_id)
        pool = await run_read(self.timeout_s, self.store.similar_pool, claim)
        pool = [c for c in pool if c.lob in user.lobs]  # never reveal claims outside the caller's LOBs
        ranked = duplicates.rank_similar(claim, pool)
        chunk, nxt = _page(ranked, limit, cursor)
        return SimilarClaimsPage(
            claim_id=claim_id, candidates=chunk, next_cursor=nxt,
            sources=[Source(tool="find_similar_claims", record_id=claim_id)]
            + [Source(tool="get_claim", record_id=c.claim_id) for c in chunk],
        )

    async def claimant_history(self, user: User, claimant_id: str, years: int, limit: int,
                               cursor: str | None) -> ClaimantHistoryPage:
        today = self.today()
        try:
            since = today.replace(year=today.year - years)
        except ValueError:  # 29 February
            since = today.replace(year=today.year - years, day=28)
        claimant = await run_read(self.timeout_s, self.store.get_claimant, claimant_id)
        claims = await run_read(self.timeout_s, self.store.claims_for_claimant, claimant_id, since.isoformat())
        visible = [c for c in claims if c.lob in user.lobs]
        if claimant is None or (not visible and claims):
            raise ToolFailure("not_found", f"Claimant {claimant_id} was not found.",
                              "Check the claimant ID format CLMT- followed by digits.", "claimant_id")
        chunk, nxt = _page(visible, limit, cursor)
        return ClaimantHistoryPage(
            claimant_id=claimant_id, years=years, next_cursor=nxt,
            claims=[HistoryClaim(claim_id=c.claim_id, loss_date=c.loss_date, loss_type=c.loss_type or "",
                                 total_amount=c.total_amount, status=c.status,  # type: ignore[arg-type]
                                 outcome=c.outcome) for c in chunk],
            sources=[Source(tool="get_claimant_history", record_id=claimant_id)],
        )

    async def extract_document(self, user: User, document_id: str) -> DocumentExtraction:
        doc = await run_read(self.timeout_s, self.store.get_document, document_id)
        if doc is not None:
            claim = await run_read(self.timeout_s, self.store.get_claim, doc.claim_id)
            if claim is None or claim.lob not in user.lobs:
                doc = None
        if doc is None:
            raise ToolFailure("not_found", f"Document {document_id} was not found.",
                              "Use a document ID listed in get_claim's document_ids (DOC- followed by digits).",
                              "document_id")
        return documents.extract(doc)

    async def queues(self) -> list[RoutingQueue]:
        recs = await run_read(self.timeout_s, self.store.queues)
        return [RoutingQueue(queue_id=q.queue_id, name=q.name, lob=q.lob,  # type: ignore[arg-type]
                             routing_rules=list(q.routing_rules)) for q in recs]

    async def fraud_indicators(self) -> list[FraudIndicator]:
        recs = await run_read(self.timeout_s, self.store.fraud_indicators)
        return [FraudIndicator(indicator_id=f.indicator_id, name=f.name, description=f.description,
                               severity=f.severity) for f in recs]  # type: ignore[arg-type]


def _masked_ssn(v: str) -> str:
    from claims_triage_mcp.security.masking import mask_ssn
    return mask_ssn(v) or "***-**-****"


def _masked_acct(v: str) -> str:
    from claims_triage_mcp.security.masking import mask_account
    return mask_account(v) or "********"
