"""Units: config, rules, validation, auth, store, request builder, response parsing, chunking."""

from __future__ import annotations

import json
import sqlite3
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from pa_review.auth import KeyRing
from pa_review.config import SERVICE_ROOT, ConfigError, Settings
from pa_review.llm import ClaudeLLM, ModelFailure, build_request, parse_response
from pa_review.pipeline import split_sections
from pa_review.rules import derive_outcome, evidence_map, is_borderline
from pa_review.schemas import DECISION_SCHEMA
from pa_review.store import Store
from pa_review.validate import is_verbatim, validate_decision


# ---------- config ----------
def test_settings_defaults_and_guards() -> None:
    s = Settings.from_env({})
    assert (s.model, s.effort_clear, s.effort_borderline, s.max_tokens) == ("claude-sonnet-5-5", "medium", "high", 16000)
    with pytest.raises(ConfigError, match="high or below"):
        Settings.from_env({"PA_EFFORT_CLEAR": "xhigh"})  # between_tools rejects xhigh
    with pytest.raises(ConfigError):
        Settings.from_env({"PA_THREAD_KEEP_TURNS": "0"})


# ---------- rules (Q-001, FR-019a) ----------
@pytest.mark.parametrize("counts,expected", [
    ({"C1": {"supports": 1, "contradicts": 0}, "C2": {"supports": 1, "contradicts": 0}}, False),  # clear approve
    ({"C1": {"supports": 0, "contradicts": 1}, "C2": {"supports": 1, "contradicts": 0}}, False),  # clear deny
    ({"C1": {"supports": 0, "contradicts": 0}, "C2": {"supports": 0, "contradicts": 0}}, False),  # nothing at all
    ({"C1": {"supports": 1, "contradicts": 1}}, True),                                              # conflict
    ({"C1": {"supports": 1, "contradicts": 0}, "C2": {"supports": 0, "contradicts": 0}}, True),    # partial
])
def test_borderline_rule(counts, expected) -> None:
    assert is_borderline(counts) is expected


def test_evidence_map_ignores_unknown() -> None:
    m = evidence_map(["C1"], [{"criterion_id": "C1", "stance": "supports"}, {"criterion_id": "C9", "stance": "supports"}])
    assert m == {"C1": {"supports": 1, "contradicts": 0}}


@pytest.mark.parametrize("statuses,outcome", [(["met", "met"], "approve"), (["met", "not_met"], "deny"),
                                              (["met", "insufficient"], "pend"), (["insufficient", "not_met"], "deny"), ([], "pend")])
def test_outcome_derivation(statuses, outcome) -> None:
    assert derive_outcome(statuses) == outcome


# ---------- validation (AC-008.1, AC-018.1, AC-020.1) ----------
def test_verbatim_check_tolerates_whitespace_and_quote_marks() -> None:
    src = "The member\n has   documented \u201cfailure\u201d of therapy."
    assert is_verbatim('documented "failure" of therapy', src)
    assert not is_verbatim("documented failure of all therapy", src)
    assert not is_verbatim("", src)


QUOTES = {
    "Q1": {"kind": "policy", "criterion_id": "C1", "stance": None},
    "Q2": {"kind": "record", "criterion_id": "C1", "stance": "supports"},
    "Q3": {"kind": "record", "criterion_id": "C1", "stance": "contradicts"},
}


def test_unknown_quote_id_rejected() -> None:  # AC-020.1
    errs = validate_decision({"assessments": [{"criterion_id": "C1", "status": "met", "quote_ids": ["Q2", "Q9"]}]}, {"C1": "x"}, QUOTES)
    assert any("unknown quote ID(s) Q9" in e for e in errs)


def test_met_without_supporting_quote_rejected() -> None:  # AC-018.1
    errs = validate_decision({"assessments": [{"criterion_id": "C1", "status": "met", "quote_ids": ["Q1"]}]}, {"C1": "x"}, QUOTES)
    assert errs == ["C1 is marked met without a supporting record quote"]
    errs = validate_decision({"assessments": [{"criterion_id": "C1", "status": "not_met", "quote_ids": ["Q2"]}]}, {"C1": "x"}, QUOTES)
    assert errs == ["C1 is marked not met without a contradicting record quote"]


def test_every_criterion_assessed_once() -> None:
    errs = validate_decision({"assessments": []}, {"C1": "x"}, QUOTES)
    assert errs == ["criterion C1 was not assessed"]


# ---------- auth and store ----------
def test_keyring_roles() -> None:
    ring = KeyRing.from_file(SERVICE_ROOT / "config" / "api-keys.dev.json")
    assert ring.authenticate("dev-key-clinician").role == "clinician"
    assert ring.authenticate("nope") is None and ring.authenticate(None) is None


def test_audit_is_append_only(tmp_path) -> None:
    store = Store(tmp_path / "x.db")
    store.create_case("PA-1", {"requested_service": "x"}, [], "u")
    store.audit("PA-1", "e", "u", {})
    for sql in ("UPDATE audit SET event='changed'", "DELETE FROM audit"):
        with pytest.raises(sqlite3.IntegrityError), store.connect() as con:
            con.execute(sql)


# ---------- request builder (D-001 - D-003, D-006) ----------
def test_thinking_gate_request_shapes() -> None:
    s = Settings()
    on = build_request(s, system="s", content=[], schema=DECISION_SCHEMA, thinking=True, effort="high")
    off = build_request(s, system="s", content=[], schema=DECISION_SCHEMA, thinking=False, effort="medium")
    assert on["thinking"] == {"type": "adaptive"} and on["output_config"]["effort"] == "high"
    assert off["thinking"] == {"type": "between_tools"} and off["output_config"]["effort"] == "medium"
    for req in (on, off):
        assert req["output_config"]["format"] == {"type": "json_schema", "schema": DECISION_SCHEMA}
        assert req["fallbacks"] == "default" and req["betas"] == ["server-side-fallback-2026-07-01"]
        assert not {"temperature", "top_p", "top_k", "tool_choice"} & set(req)
        assert "budget_tokens" not in json.dumps(req)


def test_thinking_off_on_other_models() -> None:
    assert build_request(Settings(model="claude-sonnet-5"), system="s", content=[], schema=None, thinking=False,
                         effort="low")["thinking"] == {"type": "disabled"}
    assert "thinking" not in build_request(Settings(model="claude-opus-5-5"), system="s", content=[], schema=None, thinking=False,
                                           effort="low")  # cannot be disabled there


def _resp(**kw):
    base = dict(stop_reason="end_turn", content=[SimpleNamespace(type="text", text='{"a": 1}')], model="claude-sonnet-5-5",
                _request_id="req_1", usage=SimpleNamespace(input_tokens=5, output_tokens=7, cache_read_input_tokens=3,
                                                           cache_creation_input_tokens=0), stop_details=None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_parse_response_paths() -> None:
    r = parse_response(_resp(content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text='{"a": 1}')]),
                       schema={}, configured_model="m", thinking=True)
    assert r.data == {"a": 1} and r.thinking_blocks == 1 and r.usage["cache_read_input_tokens"] == 3
    with pytest.raises(ModelFailure, match="declined"):
        parse_response(_resp(stop_reason="refusal", stop_details=SimpleNamespace(category="bio")), schema={}, configured_model="m", thinking=False)
    with pytest.raises(ModelFailure, match="max_tokens"):
        parse_response(_resp(stop_reason="max_tokens"), schema={}, configured_model="m", thinking=False)
    with pytest.raises(ModelFailure, match="valid JSON"):
        parse_response(_resp(content=[SimpleNamespace(type="text", text="not json")]), schema={}, configured_model="m", thinking=False)


def test_client_maps_api_errors() -> None:
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.RateLimitError("slow down", response=httpx.Response(429, request=req), body=None)

    def boom(**_):
        raise err

    sdk = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=boom)))
    with pytest.raises(ModelFailure, match="429"):
        ClaudeLLM(Settings(), sdk=sdk).call(task="decision", system="s", content=[], schema=None, thinking=False, effort="low")


# ---------- chunking (FR-010) ----------
def test_split_sections_keeps_headings_and_size() -> None:
    text = "".join(f"Section {i}. Part\n" + "x" * 900 + "\n" for i in range(1, 11))
    chunks = split_sections(text, 2500)
    assert len(chunks) > 1 and all(len(c) <= 2500 for c in chunks)
    assert "".join(chunks) == text
    assert split_sections("short", 2500) == ["short"]
