"""Typed settings loaded from CLAIMS_MCP_* environment variables (FR-004, NFR-005)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Transport = Literal["stdio", "http"]


class ConfigError(ValueError):
    """Raised at start-up when a setting is missing or out of bounds."""


def _int(env: dict[str, str], key: str, default: int, lo: int, hi: int) -> int:
    raw = env.get(key)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} must be an integer, got {raw!r}") from exc
    if not lo <= value <= hi:
        raise ConfigError(f"{key} must be between {lo} and {hi}, got {value}")
    return value


def _float(env: dict[str, str], key: str, default: float, lo: float, hi: float) -> float:
    raw = env.get(key)
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} must be a number, got {raw!r}") from exc
    if not lo <= value <= hi:
        raise ConfigError(f"{key} must be between {lo} and {hi}, got {value}")
    return value


@dataclass(frozen=True)
class Settings:
    transport: Transport = "stdio"
    host: str = "127.0.0.1"
    port: int = 8000
    data_dir: Path = Path("data")
    api_keys_file: Path = Path("config/api-keys.dev.json")
    local_user: str = "u-adj-prop"
    allowed_origins: tuple[str, ...] = field(default_factory=tuple)
    rate_limit_per_min: int = 60
    max_body_bytes: int = 1_048_576
    max_response_chars: int = 25_000
    policy_cache_ttl_s: int = 900
    token_ttl_s: int = 300
    adapter_timeout_s: float = 5.0
    audit_retention_days: int = 90
    log_level: str = "INFO"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "claims.db"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        env = dict(os.environ if env is None else env)
        p = "CLAIMS_MCP_"
        transport = env.get(p + "TRANSPORT", "stdio").strip().lower()
        if transport not in ("stdio", "http"):
            raise ConfigError(f"{p}TRANSPORT must be 'stdio' or 'http', got {transport!r}")
        level = env.get(p + "LOG_LEVEL", "INFO").upper()
        if level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
            raise ConfigError(f"{p}LOG_LEVEL must be DEBUG, INFO, WARNING or ERROR, got {level!r}")
        origins = tuple(o.strip() for o in env.get(p + "ALLOWED_ORIGINS", "").split(",") if o.strip())
        return cls(
            transport=transport,  # type: ignore[arg-type]
            host=env.get(p + "HOST", "127.0.0.1"),
            port=_int(env, p + "PORT", 8000, 1, 65535),
            data_dir=Path(env.get(p + "DATA_DIR", "data")),
            api_keys_file=Path(env.get(p + "API_KEYS_FILE", "config/api-keys.dev.json")),
            local_user=env.get(p + "LOCAL_USER", "u-adj-prop"),
            allowed_origins=origins,
            rate_limit_per_min=_int(env, p + "RATE_LIMIT_PER_MIN", 60, 1, 10_000),
            max_body_bytes=_int(env, p + "MAX_BODY_BYTES", 1_048_576, 1024, 16 * 1_048_576),
            max_response_chars=_int(env, p + "MAX_RESPONSE_CHARS", 25_000, 1_000, 1_000_000),
            policy_cache_ttl_s=_int(env, p + "POLICY_CACHE_TTL_S", 900, 0, 86_400),
            token_ttl_s=_int(env, p + "TOKEN_TTL_S", 300, 30, 3_600),
            adapter_timeout_s=_float(env, p + "ADAPTER_TIMEOUT_S", 5.0, 0.05, 60.0),
            audit_retention_days=_int(env, p + "AUDIT_RETENTION_DAYS", 90, 1, 3_650),
            log_level=level,
        )
