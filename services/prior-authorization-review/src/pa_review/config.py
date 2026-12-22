"""Settings (D-001, D-002, NFR-011)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[2]
EFFORTS = ("low", "medium", "high", "xhigh", "max")


class ConfigError(ValueError):
    """Invalid configuration, detected before any model call."""


@dataclass(frozen=True)
class Settings:
    model: str = "claude-sonnet-5-5"
    effort_clear: str = "medium"
    effort_borderline: str = "high"
    max_tokens: int = 16000
    policy_chunk_chars: int = 60_000
    thread_compact_chars: int = 12_000
    thread_keep_turns: int = 6
    prompts_dir: Path = SERVICE_ROOT / "prompts"
    db_path: Path = Path("data/pa.db")
    api_keys_file: Path = SERVICE_ROOT / "config" / "api-keys.dev.json"
    refusal_fallback: bool = True
    gate_pass_threshold: float = 1.0
    gate_consistency_threshold: float = 1.0

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        env = dict(os.environ if env is None else env)

        def num(key: str, default: int, lo: int, hi: int) -> int:
            raw = env.get(key)
            if not raw:
                return default
            try:
                v = int(raw)
            except ValueError as exc:
                raise ConfigError(f"{key} must be an integer") from exc
            if not lo <= v <= hi:
                raise ConfigError(f"{key} must be between {lo} and {hi}")
            return v

        clear = env.get("PA_EFFORT_CLEAR", "medium")
        borderline = env.get("PA_EFFORT_BORDERLINE", "high")
        for name, val in (("PA_EFFORT_CLEAR", clear), ("PA_EFFORT_BORDERLINE", borderline)):
            if val not in EFFORTS:
                raise ConfigError(f"{name} must be one of {', '.join(EFFORTS)}")
        if clear in ("xhigh", "max"):
            raise ConfigError("PA_EFFORT_CLEAR must be high or below: thinking-off (between_tools) rejects xhigh / max")
        return cls(
            model=env.get("PA_MODEL", "claude-sonnet-5-5"),
            effort_clear=clear,
            effort_borderline=borderline,
            max_tokens=num("PA_MAX_TOKENS", 16000, 2048, 64000),
            policy_chunk_chars=num("PA_POLICY_CHUNK_CHARS", 60_000, 2_000, 600_000),
            thread_compact_chars=num("PA_THREAD_COMPACT_CHARS", 12_000, 1_000, 400_000),
            thread_keep_turns=num("PA_THREAD_KEEP_TURNS", 6, 1, 50),
            prompts_dir=Path(env.get("PA_PROMPTS_DIR", str(SERVICE_ROOT / "prompts"))),
            db_path=Path(env.get("PA_DB_PATH", "data/pa.db")),
            api_keys_file=Path(env.get("PA_API_KEYS_FILE", str(SERVICE_ROOT / "config" / "api-keys.dev.json"))),
            refusal_fallback=env.get("PA_REFUSAL_FALLBACK", "true").lower() != "false",
        )
