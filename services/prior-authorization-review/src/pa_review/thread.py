"""Case thread with client-side compaction and persisted memory (FR-024 – FR-026, D-005).

Each turn is a fresh request built from stored text: the thread prompt, the case recommendation (quotes
truncated: bulky material pruned, FR-025), remembered findings, the compacted summary, the last N turns
verbatim and the new question. Thinking is off in thread turns, so no thinking blocks ever need to be
replayed after older turns are compacted.
"""

from __future__ import annotations

from pa_review.config import Settings
from pa_review.llm import LLM
from pa_review.registry import Registry
from pa_review.schemas import COMPACTION_SCHEMA
from pa_review.store import Store

QUOTE_CHARS = 400
TURN_CHARS = 2000


class Thread:
    def __init__(self, settings: Settings, llm: LLM, store: Store, registry: Registry):
        self.settings, self.llm, self.store, self.registry = settings, llm, store, registry

    def _compact(self, case_id: str, older: list[dict]) -> None:
        version = self.registry.resolve("compaction", case_id)
        memory = self.store.memory(case_id)
        transcript = "\n".join(f"{m['role']}: {m['text']}" for m in older)
        content = [{"type": "text", "text": f"Earlier summary:\n{memory['summary'] or '(none)'}\n\nConversation to compress:\n{transcript}"}]
        r = self.llm.call(task="compaction", system=self.registry.text("compaction", version), content=content,
                          schema=COMPACTION_SCHEMA, thinking=False, effort="low", meta={"case_id": case_id})
        data = r.data or {}
        findings = memory["findings"] + [f for f in data.get("findings", []) if f not in memory["findings"]]
        self.store.save_memory(case_id, data.get("summary", ""), findings)
        self.store.mark_compacted([m["id"] for m in older])
        self.store.audit(case_id, "thread_compacted", "system", {"messages": len(older), "usage": r.usage},
                         prompt_version=f"compaction@{version}", model_id=r.model)

    def ask(self, case_id: str, text: str, actor: str) -> tuple[str, bool]:
        case = self.store.get_case(case_id)
        if case is None:
            raise KeyError(case_id)
        keep = self.settings.thread_keep_turns * 2  # a turn is a question and an answer
        messages = self.store.messages(case_id)
        compacted = False
        if sum(len(m["text"]) for m in messages) + len(text) > self.settings.thread_compact_chars and len(messages) > keep:
            self._compact(case_id, messages[:-keep])
            messages = messages[-keep:]
            compacted = True

        memory = self.store.memory(case_id)
        rec = case.get("recommendation") or {}
        parts = [f"Case {case_id}: {case['request']['requested_service']} ({case['request']['payer']}). Status {case['status']}."]
        if rec:
            parts.append(f"Recommendation: {rec['outcome']} (borderline: {rec['borderline']}).")
            parts += [f"{a['criterion_id']} {a['status']}: {a['criterion']} [{', '.join(a['quote_ids'])}]" for a in rec["assessments"]]
            parts += [f"{q['quote_id']} ({q['doc_id']}, {q['location']}): \"{q['text'][:QUOTE_CHARS]}\"" for q in rec["quotes"]]
        if case.get("signoff"):
            s = case["signoff"]
            parts.append(f"Signed off by {s['clinician_id']}: {s['action']} -> {s['final_outcome']}.")
        parts.append("Remembered findings:\n" + ("\n".join(f"- {f}" for f in memory["findings"]) or "(none)"))
        parts.append("Summary of earlier conversation:\n" + (memory["summary"] or "(none)"))
        parts.append("Recent conversation:\n" + ("\n".join(f"{m['role']}: {m['text'][:TURN_CHARS]}" for m in messages) or "(none)"))
        parts.append(f"Clinician's question: {text}")

        version = self.registry.resolve("thread", case_id)
        r = self.llm.call(task="thread", system=self.registry.text("thread", version), content=[{"type": "text", "text": "\n\n".join(parts)}],
                          schema=None, thinking=False, effort=self.settings.effort_clear, meta={"case_id": case_id, "question": text})
        self.store.add_message(case_id, "clinician", text)
        self.store.add_message(case_id, "assistant", r.text)
        self.store.audit(case_id, "thread_message", actor, {"compacted": compacted, "usage": r.usage},
                         prompt_version=f"thread@{version}", model_id=r.model)
        return r.text, compacted
