"""Policy Guard: role and line-of-business checks (FR-034, FR-035, FR-042), and a rate limiter (NFR-007)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

from claims_triage_mcp.adapters.ports import ClaimRecord
from claims_triage_mcp.errors import ToolFailure, claim_not_found
from claims_triage_mcp.security.auth import User


def require_claim_access(user: User, claim: ClaimRecord | None, claim_id: str) -> ClaimRecord:
    """A missing claim and a claim outside the user's LOBs give the same not_found (FR-042)."""
    if claim is None or claim.lob not in user.lobs:
        raise claim_not_found(claim_id)
    return claim


def require_write(user: User) -> None:
    if not user.can_write:
        raise ToolFailure(
            "forbidden",
            f"Role {user.role} cannot change claims.",
            "Ask an adjuster or senior adjuster for this line of business to make the change.",
        )


class RateLimiter:
    """Sliding one-minute window per key."""

    def __init__(self, per_minute: int, clock: Callable[[], float] = time.monotonic):
        self.per_minute = per_minute
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        """Returns (allowed, retry_after_seconds)."""
        now = self._clock()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] >= 60:
                q.popleft()
            if len(q) >= self.per_minute:
                return False, max(1, int(60 - (now - q[0])) + 1)
            q.append(now)
            return True, 0
