"""Append-only Audit Log with 90-day retention (NFR-012, AD-005)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from claims_triage_mcp.adapters.sqlite_store import SqliteStore
from claims_triage_mcp.logging_setup import current_trace_id
from claims_triage_mcp.security.auth import User
from claims_triage_mcp.security.masking import mask_payload


class AuditLog:
    def __init__(self, store: SqliteStore, clock: Callable[[], datetime], retention_days: int):
        self._store = store
        self._clock = clock
        self._retention = timedelta(days=retention_days)

    def build(
        self,
        user: User,
        tool: str,
        args: dict,
        outcome: str,
        *,
        claim_id: str | None = None,
        rationale: str | None = None,
        prev_queue: str | None = None,
        new_queue: str | None = None,
    ) -> tuple[str, dict]:
        """Build an audit row without writing it, for use inside a caller's transaction."""
        audit_id = f"AUD-{uuid.uuid4().hex[:12].upper()}"
        safe_args = {k: v for k, v in args.items() if k != "confirm_token"}
        return audit_id, {
            "audit_id": audit_id, "trace_id": current_trace_id(), "user_id": user.user_id, "role": user.role,
            "tool": tool, "claim_id": claim_id, "masked_args": json.dumps(mask_payload(safe_args)),
            "rationale": rationale, "prev_queue": prev_queue, "new_queue": new_queue, "outcome": outcome,
            "created_at": self._clock().isoformat(),
        }

    def record(self, user: User, tool: str, args: dict, outcome: str, **kw: str | None) -> str:
        audit_id, row = self.build(user, tool, args, outcome, **kw)
        self._store.insert_audit(row)
        return audit_id

    def purge(self) -> int:
        return self._store.purge_audit((self._clock() - self._retention).isoformat())
