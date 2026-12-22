# Threat Model – Invoice Extraction Service (training build)

Scope: the CLI and the HTTP API, the calls to the Claude API, and the local output files. Method: STRIDE over the trust boundaries in HLSA §10. No security architecture document exists yet.

## Trust boundaries
1. **Invoice files / HTTP uploads → service.** Untrusted: they come from suppliers and may contain malformed content or text aimed at the model.
2. **Model output → validator.** Untrusted: LLM output is probabilistic input, never trusted data (BR-008).
3. **Service → local outputs.** Sensitive: supplier financial data and raw model responses.

## Threats and controls
| # | STRIDE | Threat | Control | Verified by |
|---|---|---|---|---|
| T1 | Tampering | Model returns wrong totals or an invented PO number | Arithmetic and PO rules on every output; null-not-guess prompt; strict schema; human review before payment | `tests/test_rules.py`, `tests/test_e2e_and_api.py` |
| T2 | Tampering via prompt injection | Invoice text tells the model to change values | Prompt says to treat invoice text as data; validator still checks the arithmetic; nothing downstream without validation | `tests/test_rules.py` (rules hold regardless of output) |
| T3 | Information disclosure | API key leaks in logs or outputs | Key only from env / SDK; logging filter redacts `sk-ant-…`; key never in records | `tests/test_units.py::test_api_key_redaction` |
| T4 | Information disclosure | Raw responses with supplier data readable by others | Run folders created owner-only where supported; local only; 30-day retention (Q-008) | `outputs.py` review |
| T5 | Spoofing | Anyone on the network calls the HTTP API | `X-API-Key` (constant-time compare); container port published on 127.0.0.1 only | `tests/test_e2e_and_api.py::test_auth_and_input_errors_are_problems` |
| T6 | Denial of service / cost | Huge or non-invoice uploads; retry loops burning tokens | 10 MiB limit; magic-byte check before any call; at most 2 calls per invoice | `tests/test_units.py`, `tests/test_extractor.py::test_two_failures_no_third_call` |
| T7 | Repudiation | No trace of which call produced a record | Request ID, model and usage per call in `usage.jsonl`; request ID on review records | `tests/test_e2e_and_api.py` (AC-026.1) |
| T8 | Misconfiguration | Wrong or missing prices give a wrong cost summary | Fail fast if the model has no price; prices in config with a recorded date | `tests/test_units.py::test_missing_price_fails_fast` |
| T9 | Container compromise | Process writes to the image | Non-root user, read-only root FS, `cap_drop: ALL`, `no-new-privileges` | `docker-compose.yml` review |

## Accepted risks
- The synthetic test set is easier than real invoices (TR-003). Add real-format invoices before trusting the accuracy figures.
- The `X-API-Key` is a shared secret; it is not enough for hosting beyond localhost (AQ-001).
- Invoice content is sent to the Claude API. Confirm data-handling terms before processing real supplier data (NFR-013).
