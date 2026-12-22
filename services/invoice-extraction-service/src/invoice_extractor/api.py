"""HTTP API (FR-030, stretch): POST /v1/invoices/extract and GET /health.

Extraction outcomes (valid / needs_review) are 200 responses; request problems are RFC 9457 problem details.
Results are also appended to the service's run folder, like the CLI.
"""

from __future__ import annotations

import hmac
import os

from fastapi import FastAPI, Request, UploadFile
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from invoice_extractor.claude_client import LLM, ClaudeClient
from invoice_extractor.config import ConfigError, PriceTable, Settings
from invoice_extractor.extractor import Extractor
from invoice_extractor.ingest import UnsupportedInput, detect
from invoice_extractor.outputs import RunWriter

TITLES = {400: "Bad Request", 401: "Unauthorized", 413: "Content Too Large", 415: "Unsupported Media Type",
          500: "Internal Server Error"}


def problem(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse({"type": "about:blank", "title": TITLES[status], "status": status, "code": code, "detail": detail},
                        status_code=status, media_type="application/problem+json")


def create_app(settings: Settings | None = None, llm: LLM | None = None, prices: PriceTable | None = None,
               api_key: str | None = None, writer: RunWriter | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    prices = prices or PriceTable.load(settings.prices_file)
    prices.require(settings.model)  # fail fast at start-up (AC-028.2)
    api_key = api_key or os.environ.get("SERVICE_API_KEY")
    if not api_key:
        raise ConfigError("SERVICE_API_KEY must be set for the HTTP API.")
    writer = writer or RunWriter(settings.output_dir, run_id="api")
    extractor = Extractor(settings, llm or ClaudeClient(settings), prices, writer)
    app = FastAPI(title="Invoice Extraction Service", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "model": settings.model}

    @app.post("/v1/invoices/extract")
    async def extract(request: Request, file: UploadFile | None = None):
        given = request.headers.get("x-api-key")
        if not given:
            return problem(401, "missing_api_key", "Send the service key in the X-API-Key header.")
        if not hmac.compare_digest(given, api_key):
            return problem(401, "invalid_api_key", "The service key is not valid.")
        if file is None:
            return problem(400, "missing_file", 'Send the invoice as a multipart form field named "file".')
        data = await file.read(settings.max_file_bytes + 1)
        if len(data) > settings.max_file_bytes:
            return problem(413, "payload_too_large", f"The file exceeds {settings.max_file_bytes} bytes.")
        name = os.path.basename(file.filename or "upload")
        try:
            if not data:
                raise UnsupportedInput("the file is empty")
            detect(data)
        except UnsupportedInput as exc:
            return problem(415, "unsupported_input", f"{name} is not a PDF, PNG or JPEG invoice ({exc}).")
        outcome = await run_in_threadpool(extractor.extract, name, data)  # sync SDK call off the event loop
        return JSONResponse(outcome.record)

    @app.exception_handler(Exception)
    async def unexpected(_request: Request, _exc: Exception):
        return problem(500, "internal_error", "Unexpected error.")

    return app


def app_from_env() -> FastAPI:  # uvicorn --factory entry point
    return create_app()
