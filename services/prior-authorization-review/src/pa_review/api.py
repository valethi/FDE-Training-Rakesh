"""HTTP API (api/prior-authorization-review-openapi.yaml): cases, sign-off, thread, audit, health."""

from __future__ import annotations

import json
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from pa_review.auth import KeyRing, User
from pa_review.config import Settings
from pa_review.llm import LLM, ClaudeLLM
from pa_review.pipeline import IntakeError, Reviewer
from pa_review.registry import Registry
from pa_review.store import Store
from pa_review.thread import Thread

MAX_BODY = 5 * 1024 * 1024
TITLES = {400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 409: "Conflict", 413: "Content Too Large",
          422: "Unprocessable Content", 500: "Internal Server Error"}


def problem(status: int, code: str, detail: str, **extra) -> JSONResponse:
    return JSONResponse({"type": "about:blank", "title": TITLES[status], "status": status, "code": code, "detail": detail, **extra},
                        status_code=status, media_type="application/problem+json")


class SignOffBody(BaseModel):
    model_config = {"extra": "forbid"}
    action: Literal["accept", "modify", "override"]
    final_outcome: Literal["approve", "deny", "pend"] | None = None
    reason: str | None = Field(default=None, max_length=2000)


class MessageBody(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(min_length=1, max_length=4000)


def create_app(settings: Settings | None = None, llm: LLM | None = None, store: Store | None = None,
               keys: KeyRing | None = None, registry: Registry | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = store or Store(settings.db_path)
    keys = keys or KeyRing.from_file(settings.api_keys_file)
    registry = registry or Registry(settings.prompts_dir)
    llm = llm or ClaudeLLM(settings)
    reviewer, thread = Reviewer(settings, llm, store, registry), Thread(settings, llm, store, registry)
    app = FastAPI(title="PA Review Service", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None)

    def auth(request: Request, *roles: str) -> User | JSONResponse:
        key = request.headers.get("x-api-key")
        if not key:
            return problem(401, "missing_api_key", "Send your key in the X-API-Key header.")
        user = keys.authenticate(key)
        if user is None:
            return problem(401, "invalid_api_key", "The API key is not recognised.")
        if roles and user.role not in roles:
            return problem(403, "forbidden_role", f"Role {user.role} cannot do this.")
        return user

    async def body(request: Request) -> bytes | JSONResponse:
        raw = await request.body()
        if len(raw) > MAX_BODY:
            return problem(413, "invalid_request", "The request body exceeds 5 MiB.")
        return raw

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "model": settings.model, "prompts": registry.stable_versions()}

    @app.post("/v1/cases", status_code=201)
    async def submit(request: Request):
        user = auth(request, "intake")
        if isinstance(user, JSONResponse):
            return user
        raw = await body(request)
        if isinstance(raw, JSONResponse):
            return raw
        try:
            payload = json.loads(raw)
            req, docs = payload["request"], payload["documents"]
            if not isinstance(req, dict) or not isinstance(docs, list):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            return problem(422, "invalid_request", "Body must be {request: {...}, documents: [...]}.")
        try:
            case = await run_in_threadpool(reviewer.submit, req, docs, user.user_id)
        except IntakeError as exc:
            return problem(422, exc.code, exc.detail, **({"missing": exc.missing} if exc.missing else {}))
        return JSONResponse(case, status_code=201)

    @app.get("/v1/cases/{case_id}")
    def get_case(case_id: str, request: Request):
        user = auth(request)
        if isinstance(user, JSONResponse):
            return user
        case = store.get_case(case_id)
        return case if case else problem(404, "not_found", f"No case {case_id}.")

    @app.post("/v1/cases/{case_id}/signoff")
    async def sign_off(case_id: str, request: Request):
        user = auth(request, "clinician")
        if isinstance(user, JSONResponse):
            return user
        try:
            b = SignOffBody.model_validate_json(await request.body())
        except ValidationError:
            return problem(422, "invalid_request", "Body must be {action, final_outcome?, reason?}.")
        case = store.get_case(case_id)
        if not case:
            return problem(404, "not_found", f"No case {case_id}.")
        if case["status"] != "pending_signoff":
            return problem(409, "not_pending", f"Case {case_id} is {case['status']}.")
        if b.action in ("modify", "override"):
            if not (b.reason and b.reason.strip()):
                return problem(422, "reason_required", f"A reason is required to {b.action} (BR-008).")
            if not b.final_outcome:
                return problem(422, "invalid_request", f"final_outcome is required to {b.action}.")
            final = b.final_outcome
        else:
            final = case["recommendation"]["outcome"]
        if not store.sign_off(case_id, user.user_id, b.action, final, b.reason):
            return problem(409, "not_pending", f"Case {case_id} was signed by someone else a moment ago.")
        store.audit(case_id, "signoff", user.user_id, {"action": b.action, "final_outcome": final, "reason": b.reason,
                                                       "recommended": case["recommendation"]["outcome"]})
        return store.get_case(case_id)

    @app.post("/v1/cases/{case_id}/messages")
    async def message(case_id: str, request: Request):
        user = auth(request, "clinician")
        if isinstance(user, JSONResponse):
            return user
        try:
            b = MessageBody.model_validate_json(await request.body())
        except ValidationError:
            return problem(422, "invalid_request", "Body must be {text} with 1 to 4000 characters.")
        if not store.get_case(case_id):
            return problem(404, "not_found", f"No case {case_id}.")
        reply, compacted = await run_in_threadpool(thread.ask, case_id, b.text, user.user_id)
        return {"reply": reply, "compacted": compacted}

    @app.get("/v1/cases/{case_id}/audit")
    def audit(case_id: str, request: Request):
        user = auth(request, "auditor")
        if isinstance(user, JSONResponse):
            return user
        if not store.get_case(case_id):
            return problem(404, "not_found", f"No case {case_id}.")
        return {"case_id": case_id, "events": store.audit_events(case_id)}

    @app.exception_handler(Exception)
    async def unexpected(_request: Request, _exc: Exception):
        return problem(500, "internal_error", "Unexpected error.")

    return app


def app_from_env() -> FastAPI:  # uvicorn --factory entry point
    return create_app()
