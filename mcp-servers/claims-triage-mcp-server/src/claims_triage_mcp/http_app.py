"""Streamable HTTP app with request hardening (FR-003, FR-033, NFR-006, NFR-007, NFR-010).

The MCP endpoint runs in stateless JSON-response mode. Before a request reaches it, this ASGI
middleware checks Origin, API key, rate limit, media types, body size and JSON syntax, and
answers failures with RFC 9457 problem+json. /health is public.
"""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from claims_triage_mcp.logging_setup import get_logger, new_trace_id
from claims_triage_mcp.state import AppState

MCP_PATH = "/mcp"
_TITLES = {400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 406: "Not Acceptable",
           413: "Content Too Large", 415: "Unsupported Media Type", 429: "Too Many Requests",
           500: "Internal Server Error"}


async def _problem(send: Send, status: int, code: str, detail: str, trace_id: str,
                   headers: dict[str, str] | None = None) -> None:
    body = json.dumps({"type": "about:blank", "title": _TITLES[status], "status": status, "code": code,
                       "detail": detail, "instance": trace_id}).encode()
    hdrs = [(b"content-type", b"application/problem+json"), (b"content-length", str(len(body)).encode()),
            (b"x-request-id", trace_id.encode())]
    if status == 401:
        hdrs.append((b"www-authenticate", b'ApiKey header="X-API-Key"'))
    for k, v in (headers or {}).items():
        hdrs.append((k.lower().encode(), v.encode()))
    await send({"type": "http.response.start", "status": status, "headers": hdrs})
    await send({"type": "http.response.body", "body": body})


class HttpHardeningMiddleware:
    def __init__(self, app: ASGIApp, state: AppState):
        self.app = app
        self.state = state

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].rstrip("/").startswith(MCP_PATH):
            await self.app(scope, receive, send)
            return
        s = self.state.settings
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        trace_id = new_trace_id(headers.get("x-request-id"))
        log = get_logger()

        origin = headers.get("origin")
        if origin and origin not in s.allowed_origins:
            await _problem(send, 403, "origin_not_allowed", f"Origin {origin} is not allowed.", trace_id)
            return
        api_key = headers.get("x-api-key")
        if not api_key:
            await _problem(send, 401, "missing_api_key", "Send your API key in the X-API-Key header.", trace_id)
            return
        user = self.state.auth.authenticate(api_key)
        if user is None:
            log.info("auth rejected", extra={"fields": {"reason": "invalid_api_key"}})
            await _problem(send, 401, "invalid_api_key", "The API key is not recognised.", trace_id)
            return
        allowed, retry = self.state.rate_limiter.allow(user.user_id)
        if not allowed:
            await _problem(send, 429, "rate_limited", f"Limit of {s.rate_limit_per_min} requests per minute reached.",
                           trace_id, {"Retry-After": str(retry)})
            return

        if scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        if not headers.get("content-type", "").lower().startswith("application/json"):
            await _problem(send, 415, "unsupported_media_type", "Content-Type must be application/json.", trace_id)
            return
        accept = headers.get("accept", "").lower()
        if not ("application/json" in accept and "text/event-stream" in accept):
            await _problem(send, 406, "not_acceptable",
                           "Accept must include application/json and text/event-stream.", trace_id)
            return

        body = bytearray()
        more = True
        while more:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            body += msg.get("body", b"")
            more = msg.get("more_body", False)
            if len(body) > s.max_body_bytes:
                await _problem(send, 413, "payload_too_large",
                               f"Request body exceeds {s.max_body_bytes} bytes.", trace_id)
                return
        try:
            parsed: Any = json.loads(body)
            if not isinstance(parsed, dict) or parsed.get("jsonrpc") != "2.0" or "method" not in parsed:
                raise ValueError("not a JSON-RPC 2.0 message")
        except ValueError:
            await _problem(send, 400, "invalid_json", "Request body is not a valid JSON-RPC 2.0 message.", trace_id)
            return

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        async def send_with_trace(message: Message) -> None:
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), (b"x-request-id", trace_id.encode())]}
            await send(message)

        await self.app(scope, replay, send_with_trace)


def build_http_app(server: MCPServer, state: AppState) -> ASGIApp:
    inner = server.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        max_request_body_size=state.settings.max_body_bytes,
        host=state.settings.host,
        # Origin and auth are enforced by HttpHardeningMiddleware; Host is not pinned so the
        # container works behind Docker port mapping and a reverse proxy.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return HttpHardeningMiddleware(inner, state)
