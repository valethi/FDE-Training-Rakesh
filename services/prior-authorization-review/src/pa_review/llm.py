"""Claude client for structured, fresh-context calls (D-001 – D-003, D-006).

Every call is a single user turn (fresh context) and, when a schema is given, returns JSON through
structured outputs (`output_config.format`). The thinking gate:
  thinking=True  -> `thinking: {type: "adaptive"}` at the borderline effort (FR-016)
  thinking=False -> `between_tools` on Claude Sonnet 5.5 (thinking off), `disabled` on models that accept it,
                    and adaptive at the given effort on models that cannot turn thinking off (FR-017; D-002)
No sampling parameters are sent (not accepted on current models). `budget_tokens` is never sent (400).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

from pa_review.config import Settings

BETWEEN_TOOLS_MODELS = {"claude-sonnet-5-5"}
CANNOT_DISABLE_THINKING = {"claude-opus-5-5", "claude-fable-5", "claude-fable-5-1", "claude-fable-5-2",
                           "claude-mythos-5-1", "claude-mythos-5-2"}
REFUSAL_FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ModelFailure(Exception):
    """The model call failed: API error after SDK retries, refusal, truncation or unparseable output (NFR-008)."""


@dataclass
class LLMResult:
    data: dict | None
    text: str
    model: str
    request_id: str | None
    usage: dict
    thinking_used: bool
    thinking_blocks: int = 0
    extra: dict = field(default_factory=dict)


class LLM(Protocol):
    def call(self, *, task: str, system: str, content: list[dict], schema: dict | None, thinking: bool, effort: str,
             meta: dict | None = None) -> LLMResult: ...


def thinking_config(model: str, thinking: bool) -> dict | None:
    if thinking:
        return {"type": "adaptive"}
    if model in BETWEEN_TOOLS_MODELS:
        return {"type": "between_tools"}
    if model in CANNOT_DISABLE_THINKING:
        return None  # thinking cannot be turned off on this model; effort keeps it short
    return {"type": "disabled"}


def build_request(settings: Settings, *, system: str, content: list[dict], schema: dict | None, thinking: bool,
                  effort: str) -> dict:
    output_config: dict[str, Any] = {"effort": effort}
    if schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    kwargs: dict[str, Any] = {
        "model": settings.model,
        "max_tokens": settings.max_tokens,
        "system": [{"type": "text", "text": system}],
        "messages": [{"role": "user", "content": content}],
        "output_config": output_config,
    }
    tc = thinking_config(settings.model, thinking)
    if tc is not None:
        kwargs["thinking"] = tc
    if settings.refusal_fallback and settings.model in REFUSAL_FALLBACK_MODELS:
        kwargs["betas"] = [FALLBACK_BETA]
        kwargs["fallbacks"] = "default"
    return kwargs


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def parse_response(response: Any, *, schema: dict | None, configured_model: str, thinking: bool) -> LLMResult:
    stop = _get(response, "stop_reason")
    if stop == "refusal":
        details = _get(response, "stop_details")
        raise ModelFailure(f"the model declined the request (category {_get(details, 'category') if details else None})")
    if stop == "max_tokens":
        raise ModelFailure("the response was cut off at max_tokens")
    blocks = list(_get(response, "content", []) or [])
    text = "".join(_get(b, "text", "") or "" for b in blocks if _get(b, "type") == "text")
    n_thinking = sum(1 for b in blocks if _get(b, "type") == "thinking")
    usage_obj = _get(response, "usage")
    usage = {k: _get(usage_obj, k, 0) or 0 for k in
             ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")}
    data = None
    if schema is not None:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ModelFailure("the model did not return valid JSON") from exc
    return LLMResult(data=data, text=text, model=_get(response, "model") or configured_model,
                     request_id=_get(response, "_request_id") or _get(response, "id"), usage=usage,
                     thinking_used=thinking, thinking_blocks=n_thinking)


class ClaudeLLM:
    def __init__(self, settings: Settings, sdk: Any = None):
        self.settings = settings
        self._sdk = sdk if sdk is not None else anthropic.Anthropic()

    def call(self, *, task: str, system: str, content: list[dict], schema: dict | None, thinking: bool, effort: str,
             meta: dict | None = None) -> LLMResult:
        kwargs = build_request(self.settings, system=system, content=content, schema=schema, thinking=thinking, effort=effort)
        try:
            response = self._sdk.beta.messages.create(**kwargs)
        except anthropic.APIStatusError as exc:
            raise ModelFailure(f"Claude API error {exc.status_code} during {task}") from exc
        except anthropic.APIConnectionError as exc:
            raise ModelFailure(f"Claude API connection error during {task}") from exc
        except (anthropic.AnthropicError, TypeError) as exc:
            raise ModelFailure(f"Claude client error during {task}: set ANTHROPIC_API_KEY") from exc
        return parse_response(response, schema=schema, configured_model=self.settings.model, thinking=thinking)
