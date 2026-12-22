"""Tool failure type rendered as a ToolError result (FR-039)."""

from __future__ import annotations

from typing import Literal

ToolErrorCode = Literal[
    "validation_error",
    "not_found",
    "forbidden",
    "token_invalid",
    "unknown_queue",
    "unsupported_document",
    "upstream_unavailable",
    "response_too_large",
]


class ToolFailure(Exception):
    """A deliberate, actionable tool failure: says what was wrong and how to fix it."""

    def __init__(self, code: ToolErrorCode, message: str, hint: str | None = None, field: str | None = None):
        super().__init__(message)
        self.code: ToolErrorCode = code
        self.message = message
        self.hint = hint
        self.field = field

    def to_dict(self) -> dict:
        err: dict[str, str] = {"code": self.code, "message": self.message}
        if self.hint:
            err["hint"] = self.hint
        if self.field:
            err["field"] = self.field
        return {"error": err}


def claim_not_found(claim_id: str) -> ToolFailure:
    # Same message for missing claims and claims outside the caller's LOB (FR-042).
    return ToolFailure(
        "not_found",
        f"Claim {claim_id} was not found.",
        "Check the claim ID format CLM- followed by digits.",
        "claim_id",
    )
