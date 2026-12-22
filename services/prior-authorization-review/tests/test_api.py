"""HTTP API contract (AC-021.1, AC-022.1, AC-024.1, AC-033.1) with the scripted fake model."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from pa_review.api import create_app
from pa_review.fake import ScriptedLLM
from pa_review.store import Store
from tests.conftest import CASES, case

INTAKE, CLIN, CLIN2, AUDIT = "dev-key-intake", "dev-key-clinician", "dev-key-clinician-2", "dev-key-auditor"


@pytest.fixture
def api(settings, registry):
    def make(**overrides):
        s = replace(settings, **overrides)
        llm = ScriptedLLM(list(CASES.values()))
        return TestClient(create_app(settings=s, llm=llm, store=Store(s.db_path), registry=registry)), llm
    return make


def h(key):
    return {"X-API-Key": key}


def submit(client, name="01-mri-clear-approve", key=INTAKE):
    return client.post("/v1/cases", json=case(name)["submission"], headers=h(key))


def test_health_is_public(api) -> None:
    c, _ = api()
    r = c.get("/health")
    assert r.status_code == 200 and r.json()["prompts"]["decision"] == "1.0.0"


def test_submit_and_never_final_without_signoff(api) -> None:  # AC-021.1
    c, _ = api()
    r = submit(c)
    assert r.status_code == 201 and r.json()["status"] == "pending_signoff"
    cid = r.json()["case_id"]
    got = c.get(f"/v1/cases/{cid}", headers=h(CLIN)).json()
    assert got["status"] == "pending_signoff" and got["signoff"] is None and got["recommendation"]["outcome"] == "approve"


def test_signoff_flow(api) -> None:  # FR-022, AC-022.1
    c, _ = api()
    cid = submit(c).json()["case_id"]
    r = c.post(f"/v1/cases/{cid}/signoff", json={"action": "override", "final_outcome": "deny", "reason": "  "}, headers=h(CLIN))
    assert r.status_code == 422 and r.json()["code"] == "reason_required"
    assert c.post(f"/v1/cases/{cid}/signoff", json={"action": "accept"}, headers=h(INTAKE)).json()["code"] == "forbidden_role"
    ok = c.post(f"/v1/cases/{cid}/signoff", json={"action": "override", "final_outcome": "pend", "reason": "Need PT dates."},
                headers=h(CLIN))
    assert ok.status_code == 200 and ok.json()["status"] == "final"
    assert ok.json()["signoff"]["final_outcome"] == "pend" and ok.json()["signoff"]["clinician_id"] == "dr.patel"
    again = c.post(f"/v1/cases/{cid}/signoff", json={"action": "accept"}, headers=h(CLIN2))
    assert again.status_code == 409 and again.json()["code"] == "not_pending"


def test_accept_takes_the_recommended_outcome(api) -> None:
    c, _ = api()
    cid = submit(c, "02-mri-clear-deny").json()["case_id"]
    r = c.post(f"/v1/cases/{cid}/signoff", json={"action": "accept"}, headers=h(CLIN))
    assert r.json()["signoff"]["final_outcome"] == "deny"


def test_intake_errors_are_problems(api) -> None:
    c, llm = api()
    r = submit(c, "07-missing-policy-rejected")
    assert r.status_code == 422 and r.json()["code"] == "missing_documents" and r.json()["missing"] == ["payer policy"]
    assert llm.calls == []
    bad = case("01-mri-clear-approve")["submission"]
    bad["request"].pop("requested_service")
    r = c.post("/v1/cases", json=bad, headers=h(INTAKE))
    assert r.status_code == 422 and r.json()["code"] == "unsupported"
    assert r.headers["content-type"].startswith("application/problem+json")


def test_auth_and_roles(api) -> None:
    c, _ = api()
    assert c.post("/v1/cases", json={}).json()["code"] == "missing_api_key"
    assert c.post("/v1/cases", json={}, headers=h("wrong")).json()["code"] == "invalid_api_key"
    assert submit(c, key=CLIN).json()["code"] == "forbidden_role"
    assert c.get("/v1/cases/PA-20990101-0001", headers=h(CLIN)).status_code == 404


def test_audit_trail(api) -> None:  # AC-033.1
    c, _ = api()
    cid = submit(c, "04-mri-borderline-conflict").json()["case_id"]
    c.post(f"/v1/cases/{cid}/signoff", json={"action": "accept"}, headers=h(CLIN))
    assert c.get(f"/v1/cases/{cid}/audit", headers=h(CLIN)).status_code == 403
    events = c.get(f"/v1/cases/{cid}/audit", headers=h(AUDIT)).json()["events"]
    names = [e["event"] for e in events]
    for needed in ("case_submitted", "policy_extraction", "records_extraction", "decision", "outcome_derived",
                   "recommendation_stored", "signoff"):
        assert needed in names
    decision = next(e for e in events if e["event"] == "decision")
    assert decision["prompt_version"] == "decision@1.0.0" and decision["model_id"] == "claude-sonnet-5-5"
    assert decision["detail"]["thinking_used"] is True and decision["created_at"]
    signoff = next(e for e in events if e["event"] == "signoff")
    assert signoff["actor"] == "dr.patel" and signoff["detail"]["final_outcome"] == "pend"


def test_thread_compaction_keeps_recent_turns_and_memory(api) -> None:  # AC-024.1
    c, llm = api(thread_compact_chars=1000, thread_keep_turns=1)
    cid = submit(c).json()["case_id"]
    compacted = []
    for i in range(4):
        r = c.post(f"/v1/cases/{cid}/messages", json={"text": f"Question {i}: " + "detail " * 60}, headers=h(CLIN))
        assert r.status_code == 200 and r.json()["reply"]
        compacted.append(r.json()["compacted"])
    assert any(compacted)
    assert any(call["task"] == "compaction" for call in llm.calls)
    last = [call for call in llm.calls if call["task"] == "thread"][-1]["content"][0]["text"]
    assert "Clinician reviewed the conservative-therapy evidence." in last  # memory reloaded
    assert "Earlier the clinician asked" in last                            # summary in context
    assert "Question 2:" in last and "Question 0:" not in last              # last N turns verbatim, older compacted
    assert all(call["thinking"] is False for call in llm.calls if call["task"] in ("thread", "compaction"))
    assert c.post(f"/v1/cases/{cid}/messages", json={"text": "x"}, headers=h(INTAKE)).status_code == 403
