"""HTTP layer: parse the request, call one use case, translate the result."""

import json
import logging
import re
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import asdict
from pathlib import Path

from .domain import Conflict, InvalidInput, Job, NotAllowed, NotFound, User
from .service import JobService

log = logging.getLogger(__name__)
WEB = Path(__file__).parent.parent / "web"
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript")}
MAX_BODY_BYTES = 10_000
REASONS = {
    200: "OK", 201: "Created", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden",
    404: "Not Found", 409: "Conflict", 500: "Internal Server Error",
}  # fmt: skip
ERRORS = {InvalidInput: (400, "invalid_input"), NotAllowed: (403, "not_allowed"),
          NotFound: (404, "not_found"), Conflict: (409, "conflict")}  # fmt: skip


def create_app(open_service: Callable[[], AbstractContextManager[JobService]]) -> Callable:
    def app(environ: dict, start_response: Callable) -> Iterable[bytes]:
        method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO", "/")
        if method == "GET" and path in PAGES:
            name, content_type = PAGES[path]
            return _send(start_response, 200, (WEB / name).read_bytes(), content_type)
        try:
            with open_service() as service:
                status, body = _handle(service, method, path, environ)
        except tuple(ERRORS) as error:
            status, code = ERRORS[type(error)]
            body = {"error": {"code": code, "message": str(error)}}
        except Exception:
            log.exception("Unhandled error on %s %s", method, path)
            status, body = 500, {"error": {"code": "internal", "message": "Something went wrong."}}
        return _send(start_response, status, json.dumps(body).encode(), "application/json")

    return app


def _handle(service: JobService, method: str, path: str, environ: dict) -> tuple[int, object]:
    user = _signed_in_user(service, environ)
    if user is None:
        return 401, {"error": {"code": "not_signed_in", "message": "Sign in to continue."}}

    if (method, path) == ("GET", "/api/jobs"):
        return 200, [asdict(job) for job in service.list_jobs(user)]
    if (method, path) == ("GET", "/api/jobs/for-review"):
        return 200, [asdict(job) for job in service.list_for_review(user)]
    if (method, path) == ("POST", "/api/jobs"):
        body = _json(environ, {"description", "cost_pence", "is_emergency"})
        job = service.create(user, body.get("description"), body.get("cost_pence"), body.get("is_emergency"))
        return 201, asdict(job)

    match = re.fullmatch(r"/api/jobs/([0-9]{1,18})/(start|approval|refusal)", path)
    if method == "POST" and match:
        return 200, asdict(_act(service, user, int(match[1]), match[2], environ))
    raise NotFound("Page not found.")


def _act(service: JobService, user: User, job_id: int, action: str, environ: dict) -> Job:
    if action == "start":
        return service.start(user, job_id)
    if action == "approval":
        return service.approve(user, job_id)
    return service.refuse(user, job_id, _json(environ, {"reason"}).get("reason"))


def _signed_in_user(service: JobService, environ: dict) -> User | None:
    scheme, _, token = environ.get("HTTP_AUTHORIZATION", "").partition(" ")
    return service.authenticate(token) if scheme == "Bearer" and token else None


def _json(environ: dict, allowed: set[str]) -> dict:
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise InvalidInput("Invalid Content-Length.") from None
    if not 0 <= length <= MAX_BODY_BYTES:
        raise InvalidInput("The request is too large.")
    try:
        body = json.loads(environ["wsgi.input"].read(length))
    except (ValueError, RecursionError):
        raise InvalidInput("Send valid JSON.") from None
    if not isinstance(body, dict) or body.keys() - allowed:
        raise InvalidInput(f"Send an object with only these fields: {', '.join(sorted(allowed))}.")
    return body


def _send(start_response: Callable, status: int, body: bytes, content_type: str) -> list[bytes]:
    start_response(f"{status} {REASONS[status]}", [
        ("Content-Type", f"{content_type}; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"),
        ("X-Content-Type-Options", "nosniff"),
        ("Cache-Control", "no-store"),
    ])  # fmt: skip
    return [body]
