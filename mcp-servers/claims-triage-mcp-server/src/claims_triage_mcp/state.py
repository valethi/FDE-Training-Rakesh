"""Application state shared by tools, resources and the HTTP layer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any

from claims_triage_mcp.adapters.cache import TTLCache
from claims_triage_mcp.adapters.sqlite_store import SqliteStore
from claims_triage_mcp.audit import AuditLog
from claims_triage_mcp.config import Settings
from claims_triage_mcp.data.seed import ensure_seeded
from claims_triage_mcp.errors import ToolFailure
from claims_triage_mcp.security.auth import ApiKeyAuthProvider, AuthProvider, User
from claims_triage_mcp.security.guard import RateLimiter
from claims_triage_mcp.services.read_service import ReadService
from claims_triage_mcp.services.routing import RoutingService
from claims_triage_mcp.services.write_gate import WriteGate


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class AppState:
    settings: Settings
    store: SqliteStore
    auth: AuthProvider
    clock: Callable[[], datetime] = utc_now
    reads: ReadService = field(init=False)
    gate: WriteGate = field(init=False)
    audit: AuditLog = field(init=False)
    routing: RoutingService = field(init=False)
    rate_limiter: RateLimiter = field(init=False)

    def __post_init__(self) -> None:
        def today() -> date:
            return self.clock().date()

        self.reads = ReadService(self.store, TTLCache(self.settings.policy_cache_ttl_s),
                                 self.settings.adapter_timeout_s, today)
        self.gate = WriteGate(self.store, lambda: self.clock(), self.settings.token_ttl_s)
        self.audit = AuditLog(self.store, lambda: self.clock(), self.settings.audit_retention_days)
        self.routing = RoutingService(self.store, self.audit, lambda: self.clock())
        self.rate_limiter = RateLimiter(self.settings.rate_limit_per_min)

    @property
    def local_user(self) -> User:
        user = self.auth.get_user(self.settings.local_user)
        if user is None:
            raise RuntimeError(f"CLAIMS_MCP_LOCAL_USER {self.settings.local_user!r} is not in the API-key file")
        return user

    def user_for(self, ctx: Any) -> User:
        """HTTP: the user behind the X-API-Key header. stdio / in-process: the configured local user (FR-037)."""
        headers = getattr(ctx, "headers", None) if ctx is not None else None
        if headers is None:
            return self.local_user
        user = self.auth.authenticate(headers.get("x-api-key"))
        if user is None:  # the HTTP middleware rejects this first; kept as a second line of defence
            raise ToolFailure("forbidden", "A valid API key is required.", "Send your key in the X-API-Key header.")
        return user


def build_state(settings: Settings, clock: Callable[[], datetime] = utc_now) -> AppState:
    store = SqliteStore(settings.db_path)
    ensure_seeded(store, settings.data_dir / "manifest.json")
    state = AppState(settings=settings, store=store, auth=ApiKeyAuthProvider.from_file(settings.api_keys_file),
                     clock=clock)
    state.audit.purge()
    state.gate.purge_expired()
    _ = state.local_user if settings.transport == "stdio" else None
    return state
