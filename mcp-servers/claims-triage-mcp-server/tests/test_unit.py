"""Unit tests: config, masking, auth, rate limiter, cache, seed (T-002, T-005, T-006, T-007)."""

from __future__ import annotations

import json
import logging
import sqlite3

import pytest

from claims_triage_mcp.adapters.cache import TTLCache
from claims_triage_mcp.adapters.sqlite_store import SqliteStore
from claims_triage_mcp.config import ConfigError, Settings
from claims_triage_mcp.data.seed import MANIFEST, seed
from claims_triage_mcp.logging_setup import JsonFormatter
from claims_triage_mcp.security.auth import ApiKeyAuthProvider, hash_key
from claims_triage_mcp.security.guard import RateLimiter
from claims_triage_mcp.security.masking import MaskingLogFilter, mask_account, mask_payload, mask_ssn, mask_text
from tests.conftest import DEV_KEYS, KEYS_FILE


# ---------- config (FR-004, NFR-005) ----------
def test_settings_defaults() -> None:
    s = Settings.from_env({})
    assert s.transport == "stdio" and s.token_ttl_s == 300 and s.policy_cache_ttl_s == 900
    assert s.max_response_chars == 25_000 and s.audit_retention_days == 90 and s.adapter_timeout_s == 5.0


def test_settings_transport_and_origins_from_env() -> None:
    s = Settings.from_env({"CLAIMS_MCP_TRANSPORT": "http", "CLAIMS_MCP_ALLOWED_ORIGINS": "http://a, http://b"})
    assert s.transport == "http" and s.allowed_origins == ("http://a", "http://b")


@pytest.mark.parametrize("key,value", [("CLAIMS_MCP_TOKEN_TTL_S", "5"), ("CLAIMS_MCP_PORT", "0"),
                                       ("CLAIMS_MCP_TRANSPORT", "sse"), ("CLAIMS_MCP_RATE_LIMIT_PER_MIN", "x")])
def test_settings_reject_out_of_range(key: str, value: str) -> None:
    with pytest.raises(ConfigError):
        Settings.from_env({key: value})


# ---------- masking (FR-036, BR-007, NFR-008) ----------
def test_mask_values() -> None:
    assert mask_ssn("912-34-4821") == "***-**-4821"
    assert mask_account("4402190193") == "****0193"
    assert mask_ssn("***-**-4821") == "***-**-4821"  # idempotent


def test_mask_payload_nested_and_free_text() -> None:
    out = mask_payload({"claimant": {"ssn_tax_id": "912-34-4821", "bank_account": "4402190193", "name": "J"},
                        "notes": ["SSN 912-34-4821 and account 4402190193"], "loss_date": "2026-11-02",
                        "amount": "28450.00"})
    text = json.dumps(out)
    assert "912-34-4821" not in text and "4402190193" not in text
    assert out["loss_date"] == "2026-11-02" and out["amount"] == "28450.00"
    assert mask_text("CLM-20931 on 2026-11-02") == "CLM-20931 on 2026-11-02"


def test_log_filter_masks_ssn() -> None:
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, "claimant ssn 912-34-4821", None, None)
    rec.fields = {"bank_account": "4402190193"}
    MaskingLogFilter().filter(rec)
    line = JsonFormatter().format(rec)
    entry = json.loads(line)
    assert "912-34-4821" not in line and "4402190193" not in line and "trace_id" in entry


# ---------- auth (FR-032, FR-037) ----------
def test_api_key_auth() -> None:
    auth = ApiKeyAuthProvider.from_file(KEYS_FILE)
    user = auth.authenticate(DEV_KEYS["u-adj-prop"])
    assert user and user.role == "adjuster" and user.lobs == {"property"}
    assert auth.authenticate("wrong") is None and auth.authenticate(None) is None
    raw = KEYS_FILE.read_text()
    assert all(k not in raw for k in DEV_KEYS.values()), "keys file must hold hashes only"
    assert hash_key("abc") == hash_key("abc") != hash_key("abd")


def test_plaintext_key_file_rejected(tmp_path) -> None:
    p = tmp_path / "k.json"
    p.write_text(json.dumps({"users": [{"user_id": "u", "role": "adjuster", "lobs": ["property"], "api_key": "x"}]}))
    with pytest.raises(ValueError, match="plaintext"):
        ApiKeyAuthProvider.from_file(p)


# ---------- rate limiter and cache (NFR-007, NFR-002) ----------
def test_rate_limiter_window() -> None:
    t = [0.0]
    rl = RateLimiter(2, clock=lambda: t[0])
    assert rl.allow("u")[0] and rl.allow("u")[0]
    allowed, retry = rl.allow("u")
    assert not allowed and retry >= 1
    t[0] = 61
    assert rl.allow("u")[0]


def test_ttl_cache_expiry() -> None:
    t = [0.0]
    c: TTLCache[str] = TTLCache(900, clock=lambda: t[0])
    c.put("k", "v")
    t[0] = 899
    assert c.get("k") == "v"
    t[0] = 900
    assert c.get("k") is None


# ---------- seed (FR-043 – FR-045, AC-043.1) ----------
def _dump(store: SqliteStore) -> list:
    with store.connect() as con:
        return [list(map(tuple, con.execute(f"SELECT * FROM {t} ORDER BY 1"))) for t in  # noqa: S608
                ("policies", "claimants", "claims", "line_items", "queues", "fraud_indicators")]


def test_seed_counts_and_determinism(tmp_path) -> None:
    a, b = SqliteStore(tmp_path / "a.db"), SqliteStore(tmp_path / "b.db")
    seed(a, tmp_path / "manifest.json")
    seed(b)
    assert _dump(a) == _dump(b)
    with a.connect() as con:
        for table, n in MANIFEST["counts"].items():
            assert con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == n  # noqa: S608
        ssns = [r[0] for r in con.execute("SELECT ssn_tax_id FROM claimants")]
    assert all(s.startswith("9") for s in ssns), "synthetic SSNs use the 9xx area"
    assert json.loads((tmp_path / "manifest.json").read_text())["duplicates"]


def test_audit_table_is_append_only(tmp_path) -> None:
    store = SqliteStore(tmp_path / "x.db")
    store.insert_audit({"audit_id": "AUD-1", "user_id": "u", "role": "adjuster", "tool": "t", "masked_args": "{}",
                        "outcome": "ok", "created_at": "2026-01-01T00:00:00+00:00"})
    with pytest.raises(sqlite3.IntegrityError), store.connect() as con:
        con.execute("UPDATE audit SET outcome='changed'")
