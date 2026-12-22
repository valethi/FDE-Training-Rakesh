"""MCP server middleware: trace ID, timing log, and strict tool-argument validation (FR-038, FR-039, NFR-013).

Runs for every request on both transports. For `tools/call` it rejects unknown argument names
and invalid values with a structured `validation_error` that names the field and says how to
fix it, instead of the SDK's plain-text validation message.
"""

from __future__ import annotations

import time
from typing import Any

from pydantic import ValidationError

from claims_triage_mcp.errors import ToolFailure
from claims_triage_mcp.logging_setup import get_logger, new_trace_id
from claims_triage_mcp.results import fail


class ToolCallMiddleware:
    def __init__(self, server: Any):
        self._server = server

    def _tool(self, name: str) -> Any:
        return self._server._tool_manager.get_tool(name)

    def _validate(self, name: str, arguments: Any) -> ToolFailure | None:
        tool = self._tool(name)
        if tool is None:
            return None  # the SDK answers unknown tools itself
        if not isinstance(arguments, dict):
            return ToolFailure("validation_error", "Tool arguments must be a JSON object.", field="arguments")
        allowed = set((tool.parameters or {}).get("properties", {}))
        unknown = sorted(set(arguments) - allowed)
        if unknown:
            return ToolFailure(
                "validation_error",
                f"Unknown argument(s) for {name}: {', '.join(unknown)}.",
                f"Allowed arguments: {', '.join(sorted(allowed))}.",
                unknown[0],
            )
        try:
            tool.fn_metadata.arg_model.model_validate(arguments)
        except ValidationError as exc:
            err = exc.errors(include_input=False)[0]
            field = ".".join(str(p) for p in err["loc"]) or "arguments"
            schema = (tool.parameters or {}).get("properties", {}).get(str(err["loc"][0]) if err["loc"] else "", {})
            hint = schema.get("description") or (f"Expected pattern {schema['pattern']}." if "pattern" in schema else None)
            return ToolFailure("validation_error", f"Invalid value for {field}: {err['msg']}.", hint, field)
        return None

    async def __call__(self, ctx: Any, call_next: Any) -> Any:
        trace_id = new_trace_id()
        started = time.perf_counter()
        params = ctx.params or {}
        name = params.get("name") if ctx.method == "tools/call" else params.get("uri") or params.get("name")
        outcome = "ok"
        try:
            if ctx.method == "tools/call":
                failure = self._validate(str(params.get("name")), params.get("arguments") or {})
                if failure is not None:
                    outcome = f"error:{failure.code}"
                    return fail(failure)
            result = await call_next(ctx)
            if getattr(result, "is_error", False):
                sc = getattr(result, "structured_content", None) or {}
                outcome = "error:" + str(sc.get("error", {}).get("code", "tool_error"))
            return result
        except Exception as exc:
            outcome = f"exception:{type(exc).__name__}"
            raise
        finally:
            if ctx.method not in ("notifications/initialized", "ping"):
                get_logger().info(
                    "mcp request",
                    extra={"trace_id": trace_id, "fields": {
                        "method": ctx.method, "target": name, "outcome": outcome,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1)}},
                )
