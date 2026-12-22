"""Review pipeline with the scripted fake model (AC-003.1, AC-008.1, AC-010.1, AC-013.1, AC-016.1, AC-017.1, AC-018.1, AC-019.1)."""

from __future__ import annotations

import pytest

from pa_review.pipeline import IntakeError, Reviewer, check_intake
from pa_review.validate import is_verbatim
from tests.conftest import CASES, case, run


@pytest.mark.parametrize("name", [n for n in CASES if CASES[n]["expected"]["outcome"] != "rejected"])
def test_regression_case_outcome_and_borderline(settings, store, registry, name) -> None:
    c = case(name)
    result, _ = run(settings, store, registry, c)
    rec = result["recommendation"]
    assert result["status"] == "pending_signoff"  # never final without sign-off (AC-021.1)
    assert rec["outcome"] == c["expected"]["outcome"]
    assert rec["borderline"] is c["expected"]["borderline"]
    assert rec["prompt_versions"] == {"policy_subagent": "1.0.0", "records_subagent": "1.0.0", "decision": "1.0.0"}  # AC-019.1
    assert rec["model_id"] == "claude-sonnet-5-5"


def test_every_cited_quote_is_verbatim_in_its_source(settings, store, registry) -> None:  # AC-008.1
    c = case("04-mri-borderline-conflict")
    result, _ = run(settings, store, registry, c)
    docs = {d["doc_id"]: d["text"] for d in c["submission"]["documents"]}
    for q in result["recommendation"]["quotes"]:
        assert is_verbatim(q["text"], docs[q["doc_id"]])


def test_thinking_gate(settings, store, registry) -> None:  # AC-016.1, AC-017.1
    _, llm = run(settings, store, registry, case("04-mri-borderline-conflict"))
    decision = next(c for c in llm.calls if c["task"] == "decision")
    assert decision["thinking"] is True and decision["effort"] == "high"
    _, llm = run(settings, store, registry, case("01-mri-clear-approve"))
    decision = next(c for c in llm.calls if c["task"] == "decision")
    assert decision["thinking"] is False and decision["effort"] == "medium"
    assert all(not c["thinking"] for c in llm.calls if c["task"] != "decision")


def test_thinking_flag_logged_in_audit(settings, store, registry) -> None:
    result, _ = run(settings, store, registry, case("05-bio-borderline-partial"))
    events = [e for e in store.audit_events(result["case_id"]) if e["event"] == "decision"]
    assert events[0]["detail"]["thinking_used"] is True and events[0]["detail"]["usage"]["output_tokens"] > 0
    assert result["recommendation"]["thinking_used"] is True and result["recommendation"]["decision_output_tokens"] > 0


def test_policy_document_first_and_cached(settings, store, registry) -> None:  # FR-002, FR-007, FR-009
    _, llm = run(settings, store, registry, case("01-mri-clear-approve"))
    call = next(c for c in llm.calls if c["task"] == "policy_extraction")
    first, second = call["content"]
    assert first["text"].startswith("<document>\n<source>C01-POL") and first["cache_control"] == {"type": "ephemeral"}
    assert "Extract the coverage criteria" in second["text"]
    assert "Lumbar spine MRI without contrast" in call["system"] and "{{" not in call["system"]


def test_long_policy_map_reduce_finds_middle_criteria(settings, store, registry) -> None:  # AC-010.1
    result, llm = run(settings, store, registry, case("06-mri-long-policy-approve"))
    assert len([c for c in llm.calls if c["task"] == "policy_extraction"]) >= 2
    assert {a["criterion_id"] for a in result["recommendation"]["assessments"]} == {"C1", "C2"}


def test_no_evidence_is_insufficient_never_met(settings, store, registry) -> None:  # AC-013.1
    result, _ = run(settings, store, registry, case("03-bio-clear-pend"))
    assert {a["status"] for a in result["recommendation"]["assessments"]} == {"insufficient"}


def test_missing_policy_rejected_without_model_call(settings, store, registry) -> None:  # AC-003.1
    c = case("07-missing-policy-rejected")
    with pytest.raises(IntakeError) as exc:
        run(settings, store, registry, c)
    assert exc.value.code == "missing_documents" and exc.value.missing == ["payer policy"]


def test_non_pa_input_is_unsupported() -> None:  # FR-023
    with pytest.raises(IntakeError) as exc:
        check_intake({"payer": "x", "patient_ref": "y"}, [])
    assert exc.value.code == "unsupported"


def test_non_verbatim_record_quote_is_dropped(settings, store, registry) -> None:  # BR-002
    c = case("01-mri-clear-approve")
    c["script"]["records"]["C01-PT"][0]["text"] = "Patient completed twelve weeks of physical therapy."  # not in the record
    result, _ = run(settings, store, registry, c)
    rec = result["recommendation"]
    c1 = next(a for a in rec["assessments"] if a["criterion_id"] == "C1")
    assert c1["status"] == "insufficient" and rec["outcome"] == "pend"
    dropped = [e for e in store.audit_events(result["case_id"]) if e["event"] == "record_quotes_verified" and e["detail"]["dropped"]]
    assert dropped


def test_invalid_citation_is_regenerated_once(settings, store, registry) -> None:  # AC-018.1 / AC-020.1
    c = case("01-mri-clear-approve")
    c["script"]["bad_first_decision"] = True
    result, llm = run(settings, store, registry, c)
    assert len([x for x in llm.calls if x["task"] == "decision"]) == 2
    assert "Your previous answer was rejected" in [x for x in llm.calls if x["task"] == "decision"][1]["content"][0]["text"]
    assert result["recommendation"]["outcome"] == "approve" and result["recommendation"]["unsupported_claims"] == []


def test_still_invalid_is_flagged_for_the_clinician(settings, store, registry) -> None:
    c = case("01-mri-clear-approve")
    c["script"]["bad_always"] = True
    result, llm = run(settings, store, registry, c)
    rec = result["recommendation"]
    assert len([x for x in llm.calls if x["task"] == "decision"]) == 2  # never a third call
    assert rec["unsupported_claims"] and any("Q99" in u for u in rec["unsupported_claims"])
    assert all("Q99" not in a["quote_ids"] for a in rec["assessments"])


def test_subagent_failure_leaves_case_in_error(settings, store, registry) -> None:  # NFR-008
    c = case("01-mri-clear-approve")
    c["script"]["fail_task"] = "records_extraction"
    result, _ = run(settings, store, registry, c)
    assert result["status"] == "error" and result["recommendation"] is None and "529" in result["error"]


def test_rollout_candidate_is_used_for_bucketed_cases(settings, store, registry, prompts_dir) -> None:
    import shutil
    shutil.copytree(prompts_dir / "decision" / "1.0.0", prompts_dir / "decision" / "1.1.0")
    entry = registry.entry("decision")
    entry["versions"]["1.1.0"] = {"author": "a", "approver": "b"}
    entry["candidate"], entry["rollout_percent"] = "1.1.0", 100
    result, _ = run(settings, store, registry, case("01-mri-clear-approve"))
    assert result["recommendation"]["prompt_versions"]["decision"] == "1.1.0"


def test_reviewer_uses_overrides(settings, store, registry) -> None:
    c = case("01-mri-clear-approve")
    from pa_review.fake import ScriptedLLM
    result = Reviewer(settings, ScriptedLLM([c]), store, registry).submit(c["submission"]["request"], c["submission"]["documents"],
                                                                         "intake.lee", overrides={"decision": "1.0.0"})
    assert result["recommendation"]["prompt_versions"]["decision"] == "1.0.0"
