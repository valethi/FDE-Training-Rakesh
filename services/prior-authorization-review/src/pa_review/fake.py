"""Scripted stand-in for Claude, driven by the regression cases' `script` blocks.

Used by the offline tests and `pa-review eval --offline` (no API key, no spend). It answers like a correct
model would: policy criteria whose quotes appear in the given chunk, scripted record evidence per document,
and a decision that cites the matching quotes. A script can make the first decision invalid
(`bad_first_decision`) or fail a call (`fail_task`) to exercise the error paths.
"""

from __future__ import annotations

from pa_review.llm import LLMResult, ModelFailure
from pa_review.validate import normalise


class ScriptedLLM:
    def __init__(self, cases: list[dict]):
        self.by_doc: dict[str, dict] = {}
        for case in cases:
            for d in case["submission"]["documents"]:
                self.by_doc[d["doc_id"]] = case.get("script", {})
        self.calls: list[dict] = []

    def _script(self, meta: dict) -> dict:
        doc_id = meta.get("doc_id") or (meta.get("quotes") or [{}])[0].get("doc_id")
        return self.by_doc.get(doc_id, {})

    def call(self, *, task, system, content, schema, thinking, effort, meta=None) -> LLMResult:
        meta = meta or {}
        self.calls.append({"task": task, "thinking": thinking, "effort": effort, "content": content, "system": system, "meta": meta})
        script = self._script(meta) if task in ("policy_extraction", "records_extraction", "decision") else {}
        if script.get("fail_task") == task:
            raise ModelFailure(f"Claude API error 529 during {task}")
        usage = {"input_tokens": 1500, "output_tokens": 900 if thinking else 300,
                 "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
        data, text = None, ""
        if task == "policy_extraction":
            chunk = normalise(meta["text"])
            crits = [c for c in script.get("policy", []) if all(normalise(q["text"]) in chunk for q in c["quotes"])]
            data = {"criteria": [{"criterion_id": f"C{i}", "criterion": c["criterion"], "quotes": c["quotes"]}
                                 for i, c in enumerate(crits, 1)]}
        elif task == "records_extraction":
            ev = script.get("records", {}).get(meta["doc_id"], [])
            data = {"evidence": ev, "no_evidence": [c for c in meta["criteria"] if c not in {e["criterion_id"] for e in ev}]}
        elif task == "decision":
            quotes, wanted = meta["quotes"], script.get("decision", {})
            assessments = []
            for cid in meta["criteria"]:
                status = wanted.get(cid, "insufficient")
                stance = {"met": ["supports"], "not_met": ["contradicts"], "insufficient": ["supports", "contradicts"]}[status]
                ids = [q["quote_id"] for q in quotes if q["criterion_id"] == cid and (q["kind"] == "policy" or q["stance"] in stance)]
                assessments.append({"criterion_id": cid, "status": status, "quote_ids": ids, "note": ""})
            if script.get("bad_first_decision") and meta.get("attempt") == 1:
                assessments[0] = {**assessments[0], "status": "met", "quote_ids": ["Q99"]}
            if script.get("bad_always"):
                assessments[0] = {**assessments[0], "status": "met", "quote_ids": ["Q99"]}
            data = {"assessments": assessments, "rationale": "Assessed against the cited quotes."}
        elif task == "compaction":
            data = {"summary": "Earlier the clinician asked about the evidence; answers cited the case quotes.",
                    "findings": ["Clinician reviewed the conservative-therapy evidence."]}
        elif task == "thread":
            text = "Based on the case quotes, see Q1 and the record quotes listed for each criterion."
        return LLMResult(data=data, text=text, model="claude-sonnet-5-5", request_id=f"req_fake_{len(self.calls):03d}", usage=usage,
                         thinking_used=thinking, thinking_blocks=1 if thinking else 0)
