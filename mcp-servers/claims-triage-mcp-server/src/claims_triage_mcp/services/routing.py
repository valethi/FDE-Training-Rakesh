"""Routing & Notes Service: commits queue changes and notes (FR-016, FR-020, FR-020a, FR-021, FR-022)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime

from claims_triage_mcp.adapters.ports import ClaimRecord, NoteRecord
from claims_triage_mcp.adapters.sqlite_store import SqliteStore
from claims_triage_mcp.adapters.timeouts import run_write
from claims_triage_mcp.audit import AuditLog
from claims_triage_mcp.models import NoteCommitted, RouteCommitted
from claims_triage_mcp.security.auth import User


class RoutingService:
    def __init__(self, store: SqliteStore, audit: AuditLog, clock: Callable[[], datetime]):
        self._store = store
        self._audit = audit
        self._clock = clock

    async def route(self, user: User, claim: ClaimRecord, queue: str, rationale: str) -> RouteCommitted:
        args = {"claim_id": claim.claim_id, "queue": queue, "rationale": rationale}
        if claim.queue_id == queue:
            # Idempotent no-op (FR-020): the attempt is audited, no assignment changes.
            await run_write(lambda: self._audit.record(
                user, "route_claim", args, "already_in_queue", claim_id=claim.claim_id, rationale=rationale,
                prev_queue=claim.queue_id, new_queue=queue))
            return RouteCommitted(outcome="already_in_queue", claim_id=claim.claim_id, previous_queue=claim.queue_id,
                                  new_queue=queue, audit_id=None)

        audit_id, row = self._audit.build(user, "route_claim", args, "routed", claim_id=claim.claim_id,
                                          rationale=rationale, prev_queue=claim.queue_id, new_queue=queue)
        await run_write(self._store.update_queue, claim.claim_id, queue, row)
        return RouteCommitted(outcome="routed", claim_id=claim.claim_id, previous_queue=claim.queue_id,
                              new_queue=queue, audit_id=audit_id)

    async def add_note(self, user: User, claim: ClaimRecord, note: str, idempotency_key: str | None) -> NoteCommitted:
        args = {"claim_id": claim.claim_id, "note": note, "idempotency_key": idempotency_key}
        if idempotency_key:
            existing = await run_write(self._store.find_note, claim.claim_id, idempotency_key)
            if existing is not None:
                await run_write(lambda: self._audit.record(user, "add_adjuster_note", args, "duplicate_ignored",
                                                           claim_id=claim.claim_id))
                return NoteCommitted(outcome="duplicate_ignored", note_id=existing.note_id, claim_id=claim.claim_id,
                                     author_id=existing.author_id, created_at=existing.created_at)
        rec = NoteRecord(note_id=f"NOTE-{uuid.uuid4().hex[:10].upper()}", claim_id=claim.claim_id,
                         author_id=user.user_id, created_at=self._clock().isoformat().replace("+00:00", "Z"),
                         text=note, idempotency_key=idempotency_key)

        _, row = self._audit.build(user, "add_adjuster_note", args, "note_added", claim_id=claim.claim_id)
        await run_write(self._store.add_note, rec, row)
        return NoteCommitted(outcome="note_added", note_id=rec.note_id, claim_id=claim.claim_id,
                             author_id=user.user_id, created_at=rec.created_at)
