"""Claude client: request builder and call wrapper (FR-003, FR-006 – FR-011, FR-025, FR-031).

Decisions from requirements v0.2 §17.2:
- D-001: forced `tool_choice` returns a 400 on Claude Sonnet 5.5, Opus 5.5 and Fable / Mythos 5.1 – 5.2, so on those
  models the request uses `tool_choice: auto` with a strict `record_invoice` tool and a system-prompt instruction.
  Other models get the forced tool choice from the source design.
- D-002: `max_tokens` 16000 (thinking counts toward it); a `max_tokens` stop is a failed attempt.
- D-004: server-side refusal fallback (`fallbacks: "default"`) on the models that support it.
The system prompt carries `cache_control`, so tools + system form the cached prefix (FR-031).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

from invoice_extractor.config import Settings
from invoice_extractor.schema import RECORD_INVOICE_TOOL, SYSTEM_PROMPT

NO_FORCED_TOOL_CHOICE = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-1", "claude-fable-5-2",
                         "claude-mythos-5-1", "claude-mythos-5-2"}
REFUSAL_FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"
USER_INSTRUCTION = "Extract this invoice by calling the record_invoice tool."


class ApiFailure(Exception):
    """The Claude API call failed after the SDK's own retries (FR-025)."""

    def __init__(self, message: str, request_id: str | None = None):
        super().__init__(message)
        self.request_id = request_id


@dataclass
class Usage:
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0


@dataclass
class CallResult:
    stop_reason: str | None
    request_id: str | None
    usage: Usage
    assistant_content: list[Any]  # passed back unchanged on the retry (keeps thinking blocks valid)
    tool_use_id: str | None = None
    tool_input: dict | None = None
    text: str = ""
    refusal_category: str | None = None
    extra: dict = field(default_factory=dict)


class LLM(Protocol):
    def call(self, messages: list[dict]) -> CallResult: ...


def first_user_message(block: dict) -> dict:
    return {"role": "user", "content": [block, {"type": "text", "text": USER_INSTRUCTION}]}


def build_request(settings: Settings, messages: list[dict]) -> dict:
    tool = {**RECORD_INVOICE_TOOL, "strict": True}
    forced = settings.model not in NO_FORCED_TOOL_CHOICE
    kwargs: dict[str, Any] = {
        "model": settings.model,
        "max_tokens": settings.max_tokens,
        "system": [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        "tools": [tool],
        "tool_choice": {"type": "tool", "name": "record_invoice"} if forced else {"type": "auto"},
        "messages": messages,
    }
    if not settings.model.startswith(("claude-haiku-4", "claude-3")):
        kwargs["output_config"] = {"effort": settings.effort}
    if settings.refusal_fallback and settings.model in REFUSAL_FALLBACK_MODELS:
        kwargs["betas"] = [FALLBACK_BETA]
        kwargs["fallbacks"] = "default"
    return kwargs


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def parse_response(response: Any, configured_model: str) -> CallResult:
    content = list(_get(response, "content", []) or [])
    usage_obj = _get(response, "usage")
    usage = Usage(
        model=_get(response, "model") or configured_model,
        input_tokens=_get(usage_obj, "input_tokens", 0) or 0,
        output_tokens=_get(usage_obj, "output_tokens", 0) or 0,
        cache_read_input_tokens=_get(usage_obj, "cache_read_input_tokens", 0) or 0,
        cache_creation_input_tokens=_get(usage_obj, "cache_creation_input_tokens", 0) or 0,
    )
    result = CallResult(
        stop_reason=_get(response, "stop_reason"),
        request_id=_get(response, "_request_id") or _get(response, "id"),
        usage=usage,
        assistant_content=content,
    )
    for block in content:
        btype = _get(block, "type")
        if btype == "tool_use" and _get(block, "name") == "record_invoice" and result.tool_input is None:
            result.tool_use_id = _get(block, "id")
            result.tool_input = _get(block, "input")
        elif btype == "text":
            result.text += _get(block, "text", "") or ""
    details = _get(response, "stop_details")
    if result.stop_reason == "refusal" and details is not None:
        result.refusal_category = _get(details, "category")
    return result


class ClaudeClient:
    """The real client. `sdk` is injectable for tests; by default the SDK resolves credentials itself."""

    def __init__(self, settings: Settings, sdk: Any = None):
        self.settings = settings
        self._sdk = sdk if sdk is not None else anthropic.Anthropic()

    def call(self, messages: list[dict]) -> CallResult:
        kwargs = build_request(self.settings, messages)
        try:
            response = self._sdk.beta.messages.create(**kwargs)
        except anthropic.APIStatusError as exc:
            raise ApiFailure(f"Claude API error {exc.status_code}: {exc.message}", exc.request_id) from exc
        except anthropic.APIConnectionError as exc:
            raise ApiFailure(f"Claude API connection error: {exc}") from exc
        except (anthropic.AnthropicError, TypeError) as exc:  # e.g. no credentials configured
            raise ApiFailure(f"Claude client error: {exc}. Set ANTHROPIC_API_KEY (or run `ant auth login`).") from exc
        return parse_response(response, self.settings.model)
