"""Write Gate: preview-then-commit with single-use confirm tokens (FR-019 – FR-019b, BR-012, AD-004).

A preview issues a token bound to the user, the tool and a hash of the arguments. A commit
must present that token within its lifetime. A token presented by another user, for another
tool or with different arguments is revoked (GD-002), so it cannot be retried.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from claims_triage_mcp.adapters.ports import TokenRecord
from claims_triage_mcp.adapters.sqlite_store import SqliteStore
from claims_triage_mcp.errors import ToolFailure
from claims_triage_mcp.security.auth import User


def args_hash(args: dict) -> str:
    canonical = json.dumps({k: v for k, v in args.items() if k != "confirm_token"}, sort_keys=True,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _invalid(why: str) -> ToolFailure:
    return ToolFailure("token_invalid", f"The confirm token is {why}. Nothing was changed.",
                       "Call the tool again without confirm_token to get a new preview, then confirm it.",
                       "confirm_token")


class WriteGate:
    def __init__(self, store: SqliteStore, clock: Callable[[], datetime], ttl_s: int):
        self._store = store
        self._clock = clock
        self._ttl = timedelta(seconds=ttl_s)

    def preview(self, user: User, tool: str, args: dict) -> tuple[str, str]:
        token = "ct_" + secrets.token_urlsafe(16)
        now = self._clock()
        expires = now + self._ttl
        self._store.insert_token(TokenRecord(
            token_hash=_token_hash(token), user_id=user.user_id, tool=tool, args_hash=args_hash(args),
            issued_at=now.isoformat(), expires_at=expires.isoformat(), used_at=None, revoked_at=None,
        ))
        return token, expires.isoformat(timespec="seconds").replace("+00:00", "Z")

    def redeem(self, user: User, tool: str, args: dict, token: str) -> None:
        th = _token_hash(token)
        rec = self._store.get_token(th)
        now = self._clock()
        if rec is None:
            raise _invalid("not recognised")
        if rec.used_at is not None:
            raise _invalid("already used")
        if rec.revoked_at is not None:
            raise _invalid("revoked")
        if now >= datetime.fromisoformat(rec.expires_at):
            raise _invalid("expired")
        if rec.user_id != user.user_id or rec.tool != tool or rec.args_hash != args_hash(args):
            self._store.revoke_token(th, now.isoformat())
            raise _invalid("for a different user, tool or set of arguments, and has been revoked")
        if not self._store.mark_token_used(th, now.isoformat()):
            raise _invalid("already used")

    def purge_expired(self, older_than: timedelta = timedelta(hours=24)) -> int:
        return self._store.purge_tokens((self._clock() - older_than).isoformat())
