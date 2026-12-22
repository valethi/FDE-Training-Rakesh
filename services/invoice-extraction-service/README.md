# Invoice Extraction Service

Extracts supplier invoices (text PDFs and scans) with Claude, validates every field, retries once with the errors, and routes each invoice to `valid` or `needs_review`. It logs tokens and cost per call and prints a cost summary per run.

Design documents are in `docs/invoice-extraction-service/` at the repository root: requirements v0.2, HLSA, OpenAPI spec and implementation plan. The threat model is in [`docs/threat-model.md`](docs/threat-model.md).

## How it works
1. **Ingestion** detects PDF, PNG or JPEG by content. Anything else is `needs_review: unsupported_input`, with no API call.
2. **Extraction** sends the invoice to Claude (`claude-sonnet-5-5`, effort `medium`) with the `record_invoice` tool. PDFs go as `document` blocks and scans as `image` blocks, so vision is used. The system prompt (null, never guess) and the tool are a cached prefix.
3. **Validation** applies Pydantic types, required fields, line items = subtotal, subtotal + tax = total (TOL 0.01), PO present, ISO 4217 currency, ISO 8601 date (ambiguous dates flagged), total > 0 and no future date.
4. **One retry**: the first response is kept unchanged and the errors go back as `tool_result` with `is_error: true`. A second failure goes to `needs_review` with the errors from both attempts, the raw response and the request ID.
5. **Cost**: `usage.jsonl` gets one line per call (input, output, cache read and cache write tokens, and cost). `summary.json` and the printed summary are computed from those lines.

### Differences from the source design (requirements v0.2 §17.2)
| ID | Change | Why |
|---|---|---|
| D-001 | `tool_choice: auto` + `strict: true` + instruction on Claude Sonnet 5.5; forced `tool_choice` only on models that accept it | Forced tool choice returns a 400 on current models; a response without the tool call counts as a failed attempt |
| D-002 | `max_tokens` 16000 instead of 2048 | Thinking is on by default and counts toward `max_tokens` |
| D-003 | Default model `claude-sonnet-5-5` (balanced tier), configurable | Requirement A-005 |
| D-004 | Server-side refusal fallback on; a final refusal goes to `needs_review: refusal` | Current models can decline with `stop_reason: refusal` |

## Setup
```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"      # Windows; .venv/bin/pip on macOS/Linux
.venv/Scripts/python -m pytest              # offline: fake Claude client, no API key needed
```

## Run the CLI (makes Claude API calls)
```bash
export ANTHROPIC_API_KEY=...                # or `ant auth login`
invoice-extract run testdata/invoices       # writes out/<run-id>/{valid,needs_review,usage}.jsonl + summary.json
invoice-extract eval testdata/invoices --expected testdata/expected.json
```
`eval` checks the source's "done when": 8 valid with the expected fields and 2 in `needs_review` (bad total, missing PO). It also reports p95 latency per invoice and cache-read tokens after the first call. A run over the 10 test invoices costs a few cents at the configured prices. The test set is synthetic: regenerate it with `python scripts/make_testset.py`, and add your own invoices plus entries in `expected.json` (G-005).

## Run the HTTP API in Docker
```bash
cp .env.example .env        # set ANTHROPIC_API_KEY and SERVICE_API_KEY
docker compose up --build -d
curl http://localhost:8080/health
curl -H "X-API-Key: $SERVICE_API_KEY" -F "file=@testdata/invoices/INV-1001-northwind.pdf" http://localhost:8080/v1/invoices/extract
```
Without Docker: `SERVICE_API_KEY=... uvicorn invoice_extractor.api:app_from_env --factory --port 8080`.

Responses are 200 with `status: valid` or `status: needs_review`. Request problems (missing key, missing file, not a PDF / PNG / JPEG, over 10 MiB) are RFC 9457 problem details. Contract: `docs/invoice-extraction-service/api/invoice-extraction-service-openapi.yaml`.

## Configuration
| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | – | Claude credential (never logged) |
| `INVOICE_MODEL` | `claude-sonnet-5-5` | Model; must have a price in the price file |
| `INVOICE_EFFORT` | `medium` | `output_config.effort` |
| `INVOICE_MAX_TOKENS` | `16000` | Per call |
| `INVOICE_TOL` | `0.01` | Arithmetic tolerance |
| `INVOICE_DATE_LOCALE` | unset | `DMY` or `MDY` for numeric dates |
| `INVOICE_PRICES_FILE` | `config/prices.json` | USD per million tokens; **check against current pricing** |
| `INVOICE_OUTPUT_DIR` | `out` | Run folders |
| `INVOICE_REFUSAL_FALLBACK` | `true` | Server-side refusal fallback |
| `SERVICE_API_KEY` | – | HTTP API key (required for the API) |

A run fails fast, before any API call, if the configured model has no price (AC-028.2).

## Quality gate
`scripts/check.sh` or `scripts/check.ps1`: ruff, pytest (offline), and `docker build` when Docker is present.

## Not built yet
Batches API mode (FR-032) is deferred. Outputs are kept locally; delete run folders after 30 days (Q-008).
