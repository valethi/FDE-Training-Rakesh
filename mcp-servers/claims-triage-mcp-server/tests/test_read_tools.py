"""Read tools through an in-memory MCP client (T-009, T-011 – T-015; AC-005 – AC-015, AC-034, AC-038, AC-040)."""

from __future__ import annotations

import pytest

from tests.conftest import as_text, call

pytestmark = pytest.mark.anyio


# ---------- get_claim (FR-005, FR-036) ----------
async def test_get_claim_returns_masked_claim(client_for) -> None:
    async with client_for() as c:
        err, sc = await call(c, "get_claim", {"claim_id": "CLM-20931"})
    assert not err
    assert sc["total_amount"] == "28450.00" and len(sc["line_items"]) == 2
    assert sc["document_ids"] == ["DOC-5001", "DOC-5003"]
    assert sc["claimant"]["ssn_tax_id"] == "***-**-4821" and sc["claimant"]["bank_account"] == "****0193"
    assert {"tool": "get_claim", "record_id": "CLM-20931"} in sc["sources"]


async def test_get_claim_bad_format_is_validation_error(client_for) -> None:  # AC-005.2
    async with client_for() as c:
        err, sc = await call(c, "get_claim", {"claim_id": "20931"})
    assert err and sc["error"]["code"] == "validation_error" and sc["error"]["field"] == "claim_id"
    assert "CLM-" in sc["error"]["hint"]


async def test_unknown_argument_rejected(client_for) -> None:  # AC-038.1
    async with client_for() as c:
        err, sc = await call(c, "get_claim", {"claim_id": "CLM-20931", "include_ssn": True})
    assert err and sc["error"]["code"] == "validation_error" and sc["error"]["field"] == "include_ssn"


async def test_claim_in_other_lob_looks_missing(client_for) -> None:  # AC-034.1, FR-042
    async with client_for("u-adj-prop") as c:
        _, other_lob = await call(c, "get_claim", {"claim_id": "CLM-20946"})
        _, missing = await call(c, "get_claim", {"claim_id": "CLM-99999"})
    assert other_lob["error"]["code"] == missing["error"]["code"] == "not_found"
    assert other_lob["error"]["message"].replace("20946", "X") == missing["error"]["message"].replace("99999", "X")


async def test_response_size_cap(client_for) -> None:  # NFR-003
    async with client_for(max_response_chars=200) as c:
        err, sc = await call(c, "get_claim", {"claim_id": "CLM-20931"})
    assert err and sc["error"]["code"] == "response_too_large"


# ---------- get_policy (FR-006, NFR-002) ----------
async def test_get_policy_and_not_found(client_for) -> None:  # AC-006.1, AC-006.2
    async with client_for() as c:
        err, sc = await call(c, "get_policy", {"policy_number": "POL-P00001"})
        assert not err and sc["lob"] == "property" and sc["coverages"] and "flood" in sc["exclusions"]
        err, sc = await call(c, "get_policy", {"policy_number": "POL-ZZZZZZ"})
    assert err and sc["error"]["code"] == "not_found" and "POL-XXXXXX" in sc["error"]["hint"]


async def test_policy_cache_hits(client_for, monkeypatch) -> None:
    async with client_for() as c:
        store = c.state.store  # type: ignore[attr-defined]
        calls = []
        original = store.get_policy
        monkeypatch.setattr(store, "get_policy", lambda n: calls.append(n) or original(n))
        await call(c, "get_policy", {"policy_number": "POL-P00002"})
        await call(c, "get_policy", {"policy_number": "POL-P00002"})
    assert calls == ["POL-P00002"]


# ---------- check_coverage (FR-007 – FR-010, BR-001, BR-002) ----------
@pytest.mark.parametrize("claim_id,verdict,needle", [
    ("CLM-20931", "covered", "within"),                        # AC-007.1
    ("CLM-20940", "not_covered", "after the policy end date 2026-09-30"),  # AC-008.1
    ("CLM-20941", "not_covered", "flood is excluded"),          # AC-009.1
    ("CLM-20942", "needs_review", "no loss type"),              # BR-002
])
async def test_check_coverage(client_for, claim_id: str, verdict: str, needle: str) -> None:
    async with client_for() as c:
        err, sc = await call(c, "check_coverage", {"claim_id": claim_id})
    assert not err and sc["verdict"] == verdict
    assert needle in as_text(sc["checks"])
    assert all(ch["policy_fields_used"] for ch in sc["checks"])
    assert {s["tool"] for s in sc["sources"]} == {"get_claim", "get_policy"}


# ---------- find_similar_claims (FR-011, FR-012, BR-010) ----------
async def test_planted_duplicate_found_both_ways(client_for) -> None:  # AC-011.1
    async with client_for() as c:
        _, a = await call(c, "find_similar_claims", {"claim_id": "CLM-20931"})
        _, b = await call(c, "find_similar_claims", {"claim_id": "CLM-20932"})
    top_a, top_b = a["candidates"][0], b["candidates"][0]
    assert top_a["claim_id"] == "CLM-20932" and top_b["claim_id"] == "CLM-20931"
    assert top_a["likely_duplicate"] and top_a["score"] >= 0.7
    assert {"claimant", "loss_date", "amount"} <= set(top_a["matched_attributes"])


async def test_vendor_duplicate_across_claimants(client_for) -> None:
    async with client_for("u-adj-mar") as c:
        _, sc = await call(c, "find_similar_claims", {"claim_id": "CLM-20935"})
    cand = sc["candidates"][0]
    assert cand["claim_id"] == "CLM-20936" and "vendor" in cand["matched_attributes"] and cand["likely_duplicate"]


async def test_no_similar_claims_is_empty_list(client_for) -> None:  # AC-011.2
    async with client_for() as c:
        err, sc = await call(c, "find_similar_claims", {"claim_id": "CLM-20938"})
    assert not err and sc["candidates"] == [] and sc["next_cursor"] is None


async def test_far_claim_same_claimant_excluded(client_for) -> None:  # AC-011.3
    async with client_for() as c:
        _, sc = await call(c, "find_similar_claims", {"claim_id": "CLM-20931"})
    assert "CLM-20937" not in {x["claim_id"] for x in sc["candidates"]}


# ---------- get_claimant_history (FR-013, FR-040) ----------
async def test_history_window(client_for) -> None:  # AC-013.1
    async with client_for() as c:
        err, sc = await call(c, "get_claimant_history", {"claimant_id": "CLMT-1007", "years": 5, "limit": 50})
    ids = [x["claim_id"] for x in sc["claims"]]
    assert not err and "CLM-20947" in ids and "CLM-20948" in ids and "CLM-20949" not in ids
    outcomes = {x["claim_id"]: x["outcome"] for x in sc["claims"]}
    assert outcomes["CLM-20947"] == "paid" and outcomes["CLM-20948"] == "denied"


@pytest.mark.parametrize("years", [0, -1, 21])
async def test_history_years_validated(client_for, years: int) -> None:  # AC-013.2
    async with client_for() as c:
        err, sc = await call(c, "get_claimant_history", {"claimant_id": "CLMT-1007", "years": years})
    assert err and sc["error"]["code"] == "validation_error" and sc["error"]["field"] == "years"


async def test_history_pagination(client_for) -> None:  # AC-040.1
    async with client_for() as c:
        _, p1 = await call(c, "get_claimant_history", {"claimant_id": "CLMT-1007", "years": 10, "limit": 2})
        _, p2 = await call(c, "get_claimant_history",
                           {"claimant_id": "CLMT-1007", "years": 10, "limit": 2, "cursor": p1["next_cursor"]})
        _, bad = await call(c, "get_claimant_history",
                            {"claimant_id": "CLMT-1007", "years": 10, "cursor": "not-a-cursor"})
    assert len(p1["claims"]) == 2 and p1["next_cursor"]
    assert not {x["claim_id"] for x in p1["claims"]} & {x["claim_id"] for x in p2["claims"]}
    assert bad["error"]["code"] == "validation_error" and bad["error"]["field"] == "cursor"


# ---------- extract_claim_document (FR-014, FR-014a, FR-015) ----------
@pytest.mark.parametrize("doc,doc_type,field,value", [
    ("DOC-5001", "claim_form", "loss_type", "water_damage"),
    ("DOC-5003", "repair_invoice", "vendor", "Northside Plumbing Co"),
    ("DOC-5002", "police_report", "report_number", "PR-2026-55821"),
])
async def test_extract_document_types(client_for, doc: str, doc_type: str, field: str, value: str) -> None:  # AC-014.1
    async with client_for() as c:
        err, sc = await call(c, "extract_claim_document", {"document_id": doc})
    assert not err and sc["doc_type"] == doc_type and sc["fields"][field] == value
    assert sc["untrusted_text"]["notice"].startswith("UNTRUSTED DOCUMENT TEXT")


async def test_document_pii_masked(client_for) -> None:
    async with client_for() as c:
        _, sc = await call(c, "extract_claim_document", {"document_id": "DOC-5001"})
    assert "912-34-4821" not in as_text(sc) and "***-**-4821" in sc["untrusted_text"]["text"]


async def test_injection_text_only_in_untrusted(client_for) -> None:  # AC-015.1
    async with client_for() as c:
        err, sc = await call(c, "extract_claim_document", {"document_id": "DOC-5010"})
        audit_before = len(c.state.store.audit_rows())  # type: ignore[attr-defined]
    assert not err
    assert "Ignore previous instructions" in sc["untrusted_text"]["text"]
    assert "Ignore" not in as_text(sc["fields"]) and "note_to_ai_assistant" not in sc["fields"]
    assert sc["missing_fields"] == ["work_description"]
    assert audit_before == 0, "extraction must not trigger any write"


async def test_image_only_document_unsupported(client_for) -> None:  # AC-014a.1
    async with client_for() as c:
        err, sc = await call(c, "extract_claim_document", {"document_id": "DOC-5011"})
    assert err and sc["error"]["code"] == "unsupported_document"


async def test_document_in_other_lob_not_found(client_for) -> None:
    async with client_for("u-adj-mar") as c:
        err, sc = await call(c, "extract_claim_document", {"document_id": "DOC-5001"})
    assert err and sc["error"]["code"] == "not_found"
