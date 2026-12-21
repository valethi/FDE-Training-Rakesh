"""Build CallToolResult values: masked structured content plus a JSON text copy (FR-036, NFR-003)."""

from __future__ import annotations

import json
from typing import Any

from mcp_types import CallToolResult, TextContent
from pydantic import BaseModel

from claims_triage_mcp.errors import ToolFailure
from claims_triage_mcp.security.masking import mask_payload


def ok(model: BaseModel | dict[str, Any], max_chars: int) -> CallToolResult:
    payload = model.model_dump(mode="json", exclude_none=False) if isinstance(model, BaseModel) else model
    payload = mask_payload(payload)
    text = json.dumps(payload, ensure_ascii=False)
    if len(text) > max_chars:
        return fail(
            ToolFailure(
                "response_too_large",
                f"The result is {len(text)} characters, above the {max_chars}-character limit.",
                "Request a smaller page with the limit argument, then follow next_cursor.",
                "limit",
            )
        )
    return CallToolResult(content=[TextContent(type="text", text=text)], structured_content=payload)


def fail(err: ToolFailure) -> CallToolResult:
    text = f"{err.code}: {err.message}" + (f" Hint: {err.hint}" if err.hint else "")
    return CallToolResult(content=[TextContent(type="text", text=text)], structured_content=err.to_dict(), is_error=True)
