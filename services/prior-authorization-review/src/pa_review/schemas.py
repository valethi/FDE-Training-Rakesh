"""Structured-output JSON schemas (D-003) and result models (FR-019)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "additionalProperties": False, "required": required or list(props), "properties": props}


QUOTE = _obj({"text": {"type": "string"}, "location": {"type": "string"}})

POLICY_SCHEMA = _obj({"criteria": {"type": "array", "items": _obj({
    "criterion_id": {"type": "string"},
    "criterion": {"type": "string"},
    "quotes": {"type": "array", "items": QUOTE},
})}})

RECORDS_SCHEMA = _obj({
    "evidence": {"type": "array", "items": _obj({
        "criterion_id": {"type": "string"},
        "stance": {"type": "string", "enum": ["supports", "contradicts"]},
        "text": {"type": "string"},
        "location": {"type": "string"},
    })},
    "no_evidence": {"type": "array", "items": {"type": "string"}},
})

DECISION_SCHEMA = _obj({
    "assessments": {"type": "array", "items": _obj({
        "criterion_id": {"type": "string"},
        "status": {"type": "string", "enum": ["met", "not_met", "insufficient"]},
        "quote_ids": {"type": "array", "items": {"type": "string"}},
        "note": {"type": "string"},
    })},
    "rationale": {"type": "string"},
})

COMPACTION_SCHEMA = _obj({"summary": {"type": "string"}, "findings": {"type": "array", "items": {"type": "string"}}})

Status = Literal["met", "not_met", "insufficient"]
Outcome = Literal["approve", "deny", "pend"]


class Quote(BaseModel):
    quote_id: str
    doc_id: str
    kind: Literal["policy", "record"]
    criterion_id: str | None
    stance: Literal["supports", "contradicts"] | None
    location: str
    text: str


class Assessment(BaseModel):
    criterion_id: str
    criterion: str
    status: Status
    quote_ids: list[str]
    note: str = ""


class Recommendation(BaseModel):
    case_id: str
    outcome: Outcome
    borderline: bool
    assessments: list[Assessment]
    quotes: list[Quote]
    rationale: str
    unsupported_claims: list[str]
    prompt_versions: dict[str, str]
    model_id: str
    thinking_used: bool
    decision_output_tokens: int
