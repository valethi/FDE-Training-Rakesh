"""Orchestrator, subagents and decision step (FR-001 – FR-023).

review(case):
  intake check -> prompt versions (registry, rollout bucket) -> policy subagent per policy (map-reduce when long)
  -> records subagent per record -> verbatim check of every quote -> borderline rule (code)
  -> decision step (thinking only if borderline) -> validation (one regeneration, then unsupported-claim flags)
  -> outcome derived in code -> recommendation pending clinician sign-off.
Any model failure leaves the case in `error` with no recommendation (NFR-008).
"""

from __future__ import annotations

import base64
import io
import re

from pypdf import PdfReader

from pa_review import rules
from pa_review.config import Settings
from pa_review.llm import LLM, LLMResult, ModelFailure
from pa_review.registry import Registry
from pa_review.schemas import DECISION_SCHEMA, POLICY_SCHEMA, RECORDS_SCHEMA, Assessment, Quote, Recommendation
from pa_review.store import Store
from pa_review.validate import is_verbatim, normalise, validate_decision

REVIEW_PROMPTS = ("policy_subagent", "records_subagent", "decision")
_SECTION = re.compile(r"^(?:#+\s|section\s+\d|\d+(?:\.\d+)*\.?\s+[A-Z])", re.IGNORECASE)


class IntakeError(Exception):
    def __init__(self, code: str, detail: str, missing: list[str] | None = None):
        super().__init__(detail)
        self.code, self.detail, self.missing = code, detail, missing or []


def document_text(doc: dict) -> str:
    if doc.get("text"):
        return doc["text"]
    if doc.get("pdf_base64"):
        reader = PdfReader(io.BytesIO(base64.b64decode(doc["pdf_base64"])))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    raise IntakeError("invalid_request", f"document {doc.get('doc_id')} has neither text nor pdf_base64")


def check_intake(request: dict, documents: list[dict]) -> None:
    """FR-003 and FR-023: reject before any model call."""
    for field in ("requested_service", "payer", "patient_ref"):
        if not str(request.get(field, "")).strip():
            raise IntakeError("unsupported", f"This is not a PA request: {field} is missing.")
    missing = []
    if not any(d.get("kind") == "policy" for d in documents):
        missing.append("payer policy")
    if not any(d.get("kind") == "record" for d in documents):
        missing.append("patient record")
    if missing:
        raise IntakeError("missing_documents", f"The case is missing: {', '.join(missing)}.", missing)


def split_sections(text: str, max_chars: int) -> list[str]:
    """Chunk a long policy by section headings, packing sections up to max_chars (FR-010)."""
    if len(text) <= max_chars:
        return [text]
    sections, current = [], []
    for line in text.splitlines(keepends=True):
        if _SECTION.match(line.strip()) and current:
            sections.append("".join(current))
            current = []
        current.append(line)
    if current:
        sections.append("".join(current))
    chunks, buf = [], ""
    for sec in sections:
        while len(sec) > max_chars:  # a single oversized section: split on paragraph boundaries
            cut = sec.rfind("\n\n", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            chunks.append(sec[:cut])
            sec = sec[cut:]
        if len(buf) + len(sec) > max_chars and buf:
            chunks.append(buf)
            buf = ""
        buf += sec
    if buf:
        chunks.append(buf)
    return chunks


def doc_block(doc_id: str, title: str, text: str, cache: bool = False) -> dict:
    block = {"type": "text", "text": f"<document>\n<source>{doc_id}: {title}</source>\n{text}\n</document>"}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return block


class Reviewer:
    def __init__(self, settings: Settings, llm: LLM, store: Store, registry: Registry):
        self.settings, self.llm, self.store, self.registry = settings, llm, store, registry

    # ---------- entry point ----------
    def submit(self, request: dict, documents: list[dict], actor: str, overrides: dict[str, str] | None = None) -> dict:
        check_intake(request, documents)
        docs = [{**d, "content": document_text(d)} for d in documents]
        case_id = self.store.next_case_id()
        self.store.create_case(case_id, request, docs, actor, status="in_review")
        self.store.audit(case_id, "case_submitted", actor, {"documents": [d["doc_id"] for d in docs]})
        try:
            rec = self.review(case_id, request, docs, overrides)
        except ModelFailure as exc:
            self.store.set_status(case_id, "error", str(exc))
            self.store.audit(case_id, "review_failed", "system", {"error": str(exc)})
        else:
            self.store.save_recommendation(case_id, rec.model_dump())
            self.store.audit(case_id, "recommendation_stored", "system", {"outcome": rec.outcome, "status": "pending_signoff"},
                             prompt_version=",".join(f"{k}@{v}" for k, v in rec.prompt_versions.items()), model_id=rec.model_id)
        return self.store.get_case(case_id)  # type: ignore[return-value]

    def _call(self, case_id: str, task: str, prompt: str, version: str, *, system: str, content: list[dict], schema: dict | None,
              thinking: bool, effort: str, meta: dict | None = None, detail: dict | None = None) -> LLMResult:
        result = self.llm.call(task=task, system=system, content=content, schema=schema, thinking=thinking, effort=effort, meta=meta)
        self.store.audit(case_id, task, "system", {**(detail or {}), "usage": result.usage, "thinking_used": result.thinking_used,
                                                   "thinking_blocks": result.thinking_blocks, "request_id": result.request_id},
                         prompt_version=f"{prompt}@{version}", model_id=result.model)
        return result

    # ---------- pipeline ----------
    def review(self, case_id: str, request: dict, docs: list[dict], overrides: dict[str, str] | None = None) -> Recommendation:
        versions = {n: self.registry.resolve(n, case_id, overrides) for n in REVIEW_PROMPTS}
        variables = {"requested_service": request["requested_service"], "payer": request["payer"]}
        criteria, policy_quotes = self._policy(case_id, docs, versions["policy_subagent"], variables)
        record_quotes = self._records(case_id, docs, criteria, versions["records_subagent"], variables)

        quotes: list[dict] = []
        for q in policy_quotes + record_quotes:
            quotes.append({**q, "quote_id": f"Q{len(quotes) + 1}"})
        by_id = {q["quote_id"]: q for q in quotes}
        counts = rules.evidence_map(criteria, [q for q in quotes if q["kind"] == "record"])
        borderline = rules.is_borderline(counts)

        decision, result, unsupported = self._decide(case_id, criteria, quotes, by_id, borderline, versions["decision"], variables)
        assessments = [Assessment(criterion_id=a["criterion_id"], criterion=criteria[a["criterion_id"]], status=a["status"],
                                  quote_ids=[q for q in a["quote_ids"] if q in by_id], note=a.get("note", ""))
                       for a in decision["assessments"]]
        outcome = rules.derive_outcome(a.status for a in assessments)
        self.store.audit(case_id, "outcome_derived", "system", {"outcome": outcome, "borderline": borderline,
                                                                "statuses": {a.criterion_id: a.status for a in assessments}})
        return Recommendation(
            case_id=case_id, outcome=outcome, borderline=borderline, assessments=assessments,  # type: ignore[arg-type]
            quotes=[Quote(**q) for q in quotes], rationale=decision.get("rationale", ""), unsupported_claims=unsupported,
            prompt_versions=versions, model_id=result.model, thinking_used=result.thinking_used,
            decision_output_tokens=int(result.usage.get("output_tokens", 0)),
        )

    def _policy(self, case_id: str, docs: list[dict], version: str, variables: dict) -> tuple[dict[str, str], list[dict]]:
        system = self.registry.render("policy_subagent", version, variables)
        merged: dict[str, dict] = {}  # normalised criterion text -> {criterion, quotes}
        dropped = 0
        for doc in (d for d in docs if d["kind"] == "policy"):
            chunks = split_sections(doc["content"], self.settings.policy_chunk_chars)
            for i, chunk in enumerate(chunks):
                content = [doc_block(doc["doc_id"], doc["title"], chunk, cache=True),
                           {"type": "text", "text": "Extract the coverage criteria for the requested service, with verbatim quotes."}]
                r = self._call(case_id, "policy_extraction", "policy_subagent", version, system=system, content=content,
                               schema=POLICY_SCHEMA, thinking=False, effort=self.settings.effort_clear,
                               meta={"doc_id": doc["doc_id"], "chunk": i, "text": chunk},
                               detail={"doc_id": doc["doc_id"], "chunk": i + 1, "chunks": len(chunks)})
                for c in (r.data or {}).get("criteria", []):
                    good = [q for q in c.get("quotes", []) if is_verbatim(q["text"], doc["content"])]
                    dropped += len(c.get("quotes", [])) - len(good)
                    if not good:
                        continue  # no verbatim quote, no criterion (BR-002)
                    key = normalise(c["criterion"])
                    slot = merged.setdefault(key, {"criterion": c["criterion"], "quotes": []})
                    for q in good:
                        if all(normalise(q["text"]) != normalise(x["text"]) for x in slot["quotes"]):
                            slot["quotes"].append({**q, "doc_id": doc["doc_id"]})
        if not merged:
            raise ModelFailure("no coverage criteria for the requested service were found in the payer policy")
        criteria, quotes = {}, []
        for n, slot in enumerate(merged.values(), start=1):
            cid = f"C{n}"
            criteria[cid] = slot["criterion"]
            for q in slot["quotes"]:
                quotes.append({"doc_id": q["doc_id"], "kind": "policy", "criterion_id": cid, "stance": None,
                               "location": q.get("location", ""), "text": q["text"]})
        self.store.audit(case_id, "policy_quotes_verified", "system", {"criteria": criteria, "dropped_quotes": dropped})
        return criteria, quotes

    def _records(self, case_id: str, docs: list[dict], criteria: dict[str, str], version: str, variables: dict) -> list[dict]:
        system = self.registry.render("records_subagent", version, variables)
        listing = "\n".join(f"{cid}: {text}" for cid, text in criteria.items())
        quotes: list[dict] = []
        for doc in (d for d in docs if d["kind"] == "record"):
            content = [doc_block(doc["doc_id"], doc["title"], doc["content"]),
                       {"type": "text", "text": f"Criteria:\n{listing}\n\nFor each criterion, quote this record verbatim or list it in no_evidence."}]
            r = self._call(case_id, "records_extraction", "records_subagent", version, system=system, content=content,
                           schema=RECORDS_SCHEMA, thinking=False, effort=self.settings.effort_clear,
                           meta={"doc_id": doc["doc_id"], "criteria": criteria}, detail={"doc_id": doc["doc_id"]})
            kept = dropped = 0
            for e in (r.data or {}).get("evidence", []):
                if e.get("criterion_id") in criteria and is_verbatim(e["text"], doc["content"]):
                    quotes.append({"doc_id": doc["doc_id"], "kind": "record", "criterion_id": e["criterion_id"], "stance": e["stance"],
                                   "location": e.get("location", ""), "text": e["text"]})
                    kept += 1
                else:
                    dropped += 1
            self.store.audit(case_id, "record_quotes_verified", "system", {"doc_id": doc["doc_id"], "kept": kept, "dropped": dropped})
        return quotes

    def _decide(self, case_id: str, criteria: dict[str, str], quotes: list[dict], by_id: dict, borderline: bool, version: str,
                variables: dict) -> tuple[dict, LLMResult, list[str]]:
        system = self.registry.render("decision", version, variables)
        lines = ["Criteria:"] + [f"{cid}: {text}" for cid, text in criteria.items()] + ["", "Quotes:"]
        for q in quotes:
            stance = f", {q['stance']}" if q["stance"] else ""
            lines.append(f'{q["quote_id"]} [{q["kind"]} {q["doc_id"]}, {q["location"]}; {q["criterion_id"]}{stance}]: "{q["text"]}"')
        lines += ["", "Assess every criterion once, citing quote IDs."]
        base = "\n".join(lines)
        effort = self.settings.effort_borderline if borderline else self.settings.effort_clear
        prompt_text, errors, result, decision = base, [], None, {}
        for attempt in (1, 2):
            result = self._call(case_id, "decision", "decision", version, system=system,
                                content=[{"type": "text", "text": prompt_text}], schema=DECISION_SCHEMA, thinking=borderline,
                                effort=effort, meta={"quotes": quotes, "criteria": criteria, "attempt": attempt},
                                detail={"borderline": borderline, "attempt": attempt})
            decision = result.data or {}
            errors = validate_decision(decision, criteria, by_id)
            if not errors:
                return decision, result, []
            self.store.audit(case_id, "decision_invalid", "system", {"attempt": attempt, "errors": errors})
            prompt_text = base + "\n\nYour previous answer was rejected:\n- " + "\n- ".join(errors) + "\nAnswer again following the rules."
        # Still invalid after one regeneration: keep only supportable claims and flag the rest (AC-018.1).
        assessed: dict[str, dict] = {}
        for a in decision.get("assessments", []):
            cid = a.get("criterion_id")
            if cid in criteria and cid not in assessed:
                assessed[cid] = {**a, "quote_ids": [q for q in a.get("quote_ids", []) if q in by_id]}
        for cid in criteria:
            a = assessed.setdefault(cid, {"criterion_id": cid, "status": "insufficient", "quote_ids": [], "note": "Not assessed."})
            if validate_decision({"assessments": [a]}, {cid: criteria[cid]}, by_id):
                a["status"], a["note"] = "insufficient", "Unsupported claim removed; clinician to review."
        assert result is not None
        return {"assessments": list(assessed.values()), "rationale": decision.get("rationale", "")}, result, errors
