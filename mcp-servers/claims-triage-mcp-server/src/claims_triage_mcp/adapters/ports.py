"""Adapter ports and record types (NFR-018, AD-003).

Services depend on these protocols, not on SQLite, so the real Policy Admin System, Claims DB
and document store can replace the mock implementation in R2+ without changing tools.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class LineItemRecord:
    line_id: str
    claim_id: str
    description: str
    amount: str
    vendor: str | None


@dataclass(frozen=True)
class ClaimantRecord:
    claimant_id: str
    name: str
    ssn_tax_id: str
    bank_account: str
    contact: str | None


@dataclass(frozen=True)
class ClaimRecord:
    claim_id: str
    policy_number: str
    claimant_id: str
    lob: str
    loss_date: str
    loss_type: str | None
    reported_date: str
    status: str
    queue_id: str | None
    total_amount: str
    outcome: str | None = None
    line_items: tuple[LineItemRecord, ...] = field(default_factory=tuple)
    document_ids: tuple[str, ...] = field(default_factory=tuple)

    @property
    def vendors(self) -> set[str]:
        return {li.vendor for li in self.line_items if li.vendor}


@dataclass(frozen=True)
class CoverageRecord:
    peril: str
    limit: str
    deductible: str


@dataclass(frozen=True)
class PolicyRecord:
    policy_number: str
    insured: str
    lob: str
    effective_from: str
    effective_to: str
    coverages: tuple[CoverageRecord, ...]
    exclusions: tuple[str, ...]


@dataclass(frozen=True)
class DocumentRecord:
    document_id: str
    claim_id: str
    file_name: str
    content: bytes


@dataclass(frozen=True)
class QueueRecord:
    queue_id: str
    name: str
    lob: str | None
    routing_rules: tuple[str, ...]


@dataclass(frozen=True)
class FraudIndicatorRecord:
    indicator_id: str
    name: str
    description: str
    severity: str


@dataclass(frozen=True)
class NoteRecord:
    note_id: str
    claim_id: str
    author_id: str
    created_at: str
    text: str
    idempotency_key: str | None


@dataclass(frozen=True)
class TokenRecord:
    token_hash: str
    user_id: str
    tool: str
    args_hash: str
    issued_at: str
    expires_at: str
    used_at: str | None
    revoked_at: str | None


class ClaimsPort(Protocol):
    def get_claim(self, claim_id: str) -> ClaimRecord | None: ...
    def get_claimant(self, claimant_id: str) -> ClaimantRecord | None: ...
    def claims_for_claimant(self, claimant_id: str, since: str) -> list[ClaimRecord]: ...
    def similar_pool(self, claim: ClaimRecord) -> list[ClaimRecord]: ...
    def update_queue(self, claim_id: str, queue_id: str) -> None: ...
    def add_note(self, note: NoteRecord) -> None: ...
    def find_note(self, claim_id: str, idempotency_key: str) -> NoteRecord | None: ...


class PolicyPort(Protocol):
    def get_policy(self, policy_number: str) -> PolicyRecord | None: ...


class DocumentPort(Protocol):
    def get_document(self, document_id: str) -> DocumentRecord | None: ...


class CatalogPort(Protocol):
    def queues(self) -> list[QueueRecord]: ...
    def fraud_indicators(self) -> list[FraudIndicatorRecord]: ...
