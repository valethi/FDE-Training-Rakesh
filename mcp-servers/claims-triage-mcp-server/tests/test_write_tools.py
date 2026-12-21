"""Write gate, routing, notes and audit (T-018 – T-021; AC-016 – AC-022, AC-035)."""

from __future__ import annotations

import pytest

from tests.conftest import call

pytestmark = pytest.mark.anyio

ROUTE = {"claim_id": "CLM-20931", "queue": "PROP-COMPLEX", "rationale": "Water loss above 25k with a likely duplicate."}


async def preview_and_commit(c, tool: str, args: dict) -> tuple[dict, tuple[bool, dict]]:
    err, preview = await call(c, tool, args)
    assert not err and preview["outcome"] == "preview"
    return preview, await call(c, tool, {**args, "confirm_token": preview["confirm_token"]})


async def test_preview_changes_nothing_then_commit_routes(client_for) -> None:  # AC-016.1
    async with client_for() as c:
        err, preview = await call(c, "route_claim", ROUTE)
        assert not err and preview["current_queue"] is None and preview["confirm_token"].startswith("ct_")
        assert c.state.store.get_claim("CLM-20931").queue_id is None
        err, done = await call(c, "route_claim", {**ROUTE, "confirm_token": preview["confirm_token"]})
        assert not err and done["outcome"] == "routed" and done["audit_id"].startswith("AUD-")
        claim = c.state.store.get_claim("CLM-20931")
        assert claim.queue_id == "PROP-COMPLEX" and claim.status == "routed"
        rows = c.state.store.audit_rows("CLM-20931")
    assert [r["outcome"] for r in rows] == ["preview", "routed"]
    assert rows[-1]["prev_queue"] is None and rows[-1]["new_queue"] == "PROP-COMPLEX"
    assert rows[-1]["rationale"] == ROUTE["rationale"]


async def test_unknown_queue_rejected(client_for) -> None:  # AC-017.1
    async with client_for() as c:
        err, sc = await call(c, "route_claim", {**ROUTE, "queue": "VIP-EXPRESS"})
        rows = c.state.store.audit_rows("CLM-20931")
    assert err and sc["error"]["code"] == "unknown_queue" and "PROP-STANDARD" in sc["error"]["hint"]
    assert rows[-1]["outcome"] == "refused:unknown_queue"


async def test_short_rationale_rejected(client_for) -> None:  # AC-018.1
    async with client_for() as c:
        err, sc = await call(c, "route_claim", {**ROUTE, "rationale": "too short"})
    assert err and sc["error"]["code"] == "validation_error" and sc["error"]["field"] == "rationale"


async def test_expired_token_rejected(client_for, clock) -> None:  # AC-019.1
    async with client_for() as c:
        _, preview = await call(c, "route_claim", ROUTE)
        clock.advance(301)
        err, sc = await call(c, "route_claim", {**ROUTE, "confirm_token": preview["confirm_token"]})
        assert c.state.store.get_claim("CLM-20931").queue_id is None
    assert err and sc["error"]["code"] == "token_invalid" and "expired" in sc["error"]["message"]


async def test_mismatched_token_is_revoked(client_for) -> None:  # AC-019.2
    async with client_for() as c:
        _, preview = await call(c, "route_claim", ROUTE)
        token = preview["confirm_token"]
        err, sc = await call(c, "route_claim", {**ROUTE, "queue": "PROP-STANDARD", "confirm_token": token})
        assert err and sc["error"]["code"] == "token_invalid"
        err, sc = await call(c, "route_claim", {**ROUTE, "confirm_token": token})
        assert err and "revoked" in sc["error"]["message"]
        assert c.state.store.get_claim("CLM-20931").queue_id is None


async def test_used_token_cannot_be_reused(client_for) -> None:  # AC-019.3
    async with client_for() as c:
        preview, (err, _) = await preview_and_commit(c, "route_claim", ROUTE)
        assert not err
        err, sc = await call(c, "route_claim", {**ROUTE, "confirm_token": preview["confirm_token"]})
    assert err and "already used" in sc["error"]["message"]


async def test_token_from_another_user_rejected(client_for, make_state) -> None:
    async with client_for("u-adj-prop") as c1:
        _, preview = await call(c1, "route_claim", ROUTE)
    async with client_for("u-sadj-all") as c2:
        err, sc = await call(c2, "route_claim", {**ROUTE, "confirm_token": preview["confirm_token"]})
    assert err and sc["error"]["code"] == "token_invalid"


async def test_route_to_current_queue_is_noop(client_for) -> None:  # AC-020.1
    async with client_for() as c:
        await preview_and_commit(c, "route_claim", ROUTE)
        _, (err, sc) = await preview_and_commit(c, "route_claim", ROUTE)
    assert not err and sc["outcome"] == "already_in_queue" and sc["audit_id"] is None


async def test_reroute_records_previous_queue(client_for) -> None:  # AC-020a.1
    async with client_for() as c:
        await preview_and_commit(c, "route_claim", ROUTE)
        moved = {**ROUTE, "queue": "SIU-REVIEW", "rationale": "Duplicate needs investigation by SIU."}
        _, (err, sc) = await preview_and_commit(c, "route_claim", moved)
        last = c.state.store.audit_rows("CLM-20931")[-1]
    assert not err and sc["previous_queue"] == "PROP-COMPLEX" and sc["new_queue"] == "SIU-REVIEW"
    assert last["prev_queue"] == "PROP-COMPLEX" and last["new_queue"] == "SIU-REVIEW"


async def test_read_only_user_cannot_write(client_for) -> None:  # AC-035.1
    async with client_for("u-ro-prop") as c:
        err, sc = await call(c, "route_claim", ROUTE)
        assert err and sc["error"]["code"] == "forbidden"
        err, sc = await call(c, "add_adjuster_note", {"claim_id": "CLM-20931", "note": "x"})
        assert err and sc["error"]["code"] == "forbidden"
        err, _ = await call(c, "get_claim", {"claim_id": "CLM-20931"})
        assert not err, "read-only users can still read"
        rows = c.state.store.audit_rows("CLM-20931")
    assert [r["outcome"] for r in rows] == ["refused:forbidden", "refused:forbidden"]


async def test_write_outside_lob_not_found(client_for) -> None:
    async with client_for("u-adj-mar") as c:
        err, sc = await call(c, "route_claim", ROUTE)
    assert err and sc["error"]["code"] == "not_found"


async def test_add_note_preview_commit(client_for) -> None:  # AC-021.1
    args = {"claim_id": "CLM-20931", "note": "Called the claimant; plumber invoice requested."}
    async with client_for() as c:
        err, preview = await call(c, "add_adjuster_note", args)
        assert not err and c.state.store.notes_for_claim("CLM-20931") == []
        err, sc = await call(c, "add_adjuster_note", {**args, "confirm_token": preview["confirm_token"]})
        notes = c.state.store.notes_for_claim("CLM-20931")
    assert not err and sc["outcome"] == "note_added" and sc["author_id"] == "u-adj-prop"
    assert len(notes) == 1 and notes[0].text == args["note"]


async def test_note_too_long(client_for) -> None:  # AC-021.2
    async with client_for() as c:
        err, sc = await call(c, "add_adjuster_note", {"claim_id": "CLM-20931", "note": "x" * 2001})
    assert err and sc["error"]["code"] == "validation_error" and sc["error"]["field"] == "note"


async def test_note_idempotency_key(client_for) -> None:  # AC-022.1
    args = {"claim_id": "CLM-20931", "note": "Site visit booked.", "idempotency_key": "visit-1"}
    async with client_for() as c:
        _, (_, first) = await preview_and_commit(c, "add_adjuster_note", args)
        _, (_, second) = await preview_and_commit(c, "add_adjuster_note", args)
        notes = c.state.store.notes_for_claim("CLM-20931")
    assert first["outcome"] == "note_added" and second["outcome"] == "duplicate_ignored"
    assert second["note_id"] == first["note_id"] and len(notes) == 1


async def test_audit_purge_after_retention(client_for, clock) -> None:  # NFR-012
    async with client_for() as c:
        await call(c, "route_claim", ROUTE)
        assert len(c.state.store.audit_rows()) == 1
        clock.advance(91 * 86400)
        assert c.state.audit.purge() == 1
        assert c.state.store.audit_rows() == []


async def test_audit_args_never_hold_token(client_for) -> None:
    async with client_for() as c:
        preview, _ = await preview_and_commit(c, "route_claim", ROUTE)
        rows = c.state.store.audit_rows("CLM-20931")
    assert all(preview["confirm_token"] not in r["masked_args"] for r in rows)
