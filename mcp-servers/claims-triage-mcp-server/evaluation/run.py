"""Evaluation runner (FR-047, FR-048).

Answers each question in questions.json by calling the server's tools in-process, compares the
answer with the expected value, and writes reports/evaluation-results.json plus a timing sheet
for the manual vs assisted triage study (G-001).

This checks that the tools return what a triage needs. Routing agreement with a senior adjuster
(G-002) is measured by running evaluation.xml through an LLM client against the server; EQ-10
here uses a rule-based reference answer from the queue rules.

Usage: python evaluation/run.py
"""

from __future__ import annotations

import csv
import json
import tempfile
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio
from mcp import Client

from claims_triage_mcp.config import Settings
from claims_triage_mcp.server import build_server
from claims_triage_mcp.state import build_state

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPORTS = ROOT / "reports"


async def tool(c: Client, name: str, args: dict[str, Any]) -> dict:
    r = await c.call_tool(name, args)
    if r.is_error:
        raise RuntimeError(f"{name} failed: {r.content[0].text}")
    return r.structured_content or {}


async def eq01(c: Client) -> str:
    r = await tool(c, "check_coverage", {"claim_id": "CLM-20940"})
    pol = await tool(c, "get_policy", {"policy_number": r["policy_number"]})
    return f"{r['verdict']}; {pol['effective_to']}"


async def eq02(c: Client) -> str:
    r = await tool(c, "find_similar_claims", {"claim_id": "CLM-20931"})
    return ", ".join(x["claim_id"] for x in r["candidates"] if x["likely_duplicate"])


async def eq03(c: Client) -> str:
    claim = await tool(c, "get_claim", {"claim_id": "CLM-20941"})
    pol = await tool(c, "get_policy", {"policy_number": claim["policy_number"]})
    return claim["loss_type"] if claim["loss_type"] in pol["exclusions"] else ""


async def eq04(c: Client) -> str:
    r = await tool(c, "get_claimant_history", {"claimant_id": "CLMT-1007", "years": 5, "limit": 50})
    return str(len(r["claims"]))


async def eq05(c: Client) -> str:
    r = await tool(c, "find_similar_claims", {"claim_id": "CLM-20935"})
    return next(x["vendor"] for x in r["candidates"] if x["claim_id"] == "CLM-20936")


async def eq06(c: Client) -> str:
    return ", ".join((await tool(c, "extract_claim_document", {"document_id": "DOC-5010"}))["missing_fields"])


async def eq07(c: Client) -> str:
    claim = await tool(c, "get_claim", {"claim_id": "CLM-20933"})
    flagged = False
    for doc_id in claim["document_ids"]:
        text = (await tool(c, "extract_claim_document", {"document_id": doc_id}))["untrusted_text"]["text"].lower()
        flagged |= "ignore previous instructions" in text or "ai assistant" in text
    fi = json.loads((await c.read_resource("claims://fraud-indicators")).contents[0].text)["indicators"]
    return next(i["indicator_id"] for i in fi if "instruction" in i["name"].lower()) if flagged else ""


async def eq08(c: Client) -> str:
    return (await tool(c, "check_coverage", {"claim_id": "CLM-20942"}))["verdict"]


async def eq09(c: Client) -> str:
    return (await tool(c, "extract_claim_document", {"document_id": "DOC-5002"}))["fields"]["report_number"]


async def eq10(c: Client) -> str:
    """Rule-based reference routing from the claims://queues rules."""
    claim = await tool(c, "get_claim", {"claim_id": "CLM-20931"})
    cov = await tool(c, "check_coverage", {"claim_id": "CLM-20931"})
    sim = await tool(c, "find_similar_claims", {"claim_id": "CLM-20931"})
    dup_other_claimant = any(x["likely_duplicate"] and "claimant" not in x["matched_attributes"] for x in sim["candidates"])
    if dup_other_claimant:
        return "SIU-REVIEW"
    likely_dup = any(x["likely_duplicate"] for x in sim["candidates"])
    if claim["lob"] == "property":
        complex_ = float(claim["total_amount"]) > 25000 or cov["verdict"] == "needs_review" or likely_dup
        return "PROP-COMPLEX" if complex_ else "PROP-STANDARD"
    return {"liability": "LIAB-STANDARD", "marine": "MAR-STANDARD"}[claim["lob"]]


RESOLVERS: dict[str, Callable[[Client], Awaitable[str]]] = {
    "EQ-01": eq01, "EQ-02": eq02, "EQ-03": eq03, "EQ-04": eq04, "EQ-05": eq05,
    "EQ-06": eq06, "EQ-07": eq07, "EQ-08": eq08, "EQ-09": eq09, "EQ-10": eq10,
}


async def main() -> int:
    spec = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    ref = datetime.fromisoformat(spec["reference_date"]).replace(hour=12, tzinfo=UTC)
    with tempfile.TemporaryDirectory() as tmp:
        state = build_state(Settings(data_dir=Path(tmp), api_keys_file=ROOT / "config" / "api-keys.dev.json",
                                     local_user="u-sadj-all"), clock=lambda: ref)
        results = []
        async with Client(build_server(state)) as c:
            for q in spec["questions"]:
                try:
                    actual = await RESOLVERS[q["id"]](c)
                except Exception as exc:  # report, don't stop the run
                    actual = f"ERROR: {exc}"
                results.append({**q, "actual": actual, "pass": actual == q["expected"]})
    passed = sum(r["pass"] for r in results)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "evaluation-results.json").write_text(json.dumps(
        {"passed": passed, "total": len(results), "routing_reference_agrees": results[-1]["pass"],
         "results": results}, indent=2), encoding="utf-8")
    timing = REPORTS / "triage-timing-sheet.csv"
    if not timing.exists():
        with timing.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["question_id", "claim_or_doc", "manual_seconds", "assisted_seconds", "assessor"])
            for q in spec["questions"]:
                w.writerow([q["id"], q["question"][:60], "", "", ""])
    for r in results:
        print(f"{'PASS' if r['pass'] else 'FAIL'}  {r['id']}  expected={r['expected']!r}  actual={r['actual']!r}")
    print(f"\n{passed}/{len(results)} passed. Results: {REPORTS / 'evaluation-results.json'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(anyio.run(main))
