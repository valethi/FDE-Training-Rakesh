# Threat Model – Claims Triage MCP Server (R1, local Docker, mock data)

Scope: the MCP server process, its stdio and Streamable HTTP interfaces, the SQLite store, and claim documents. Method: STRIDE per trust boundary (HLSA §10). A full security architecture is still to come (plan GD-005).

## Trust boundaries
1. **MCP client → server** (untrusted: the client and the AI model may be wrong or manipulated).
2. **Claim documents → Document Extractor** (untrusted: third-party content).
3. **Server → data store** (trusted, same container; synthetic PII in R1).

## Threats and controls
| # | Threat (STRIDE) | Example | Control in this build | Verified by |
|---|---|---|---|---|
| T1 | Spoofing | Call without a key, or with a guessed key | Per-user API keys, SHA-256 hashed, constant-time compare; 401 problem+json | `test_http.py::test_missing_or_invalid_key_401` |
| T2 | Elevation of privilege | Read-only user routes a claim | Role check before every write; refusal audited | `test_write_tools.py::test_read_only_user_cannot_write` |
| T3 | Information disclosure | Property adjuster reads a marine claim or learns that it exists | LOB scope on every read, write, document, history and duplicate search; same `not_found` for hidden and missing claims | `test_claim_in_other_lob_looks_missing`, `test_document_in_other_lob_not_found` |
| T4 | Information disclosure | SSN or bank number in a response or log | Field and pattern masking on every result and log line | `test_pii_scan_over_every_tool_and_resource`, `test_log_filter_masks_ssn` |
| T5 | Tampering via prompt injection | Invoice text tells the AI to route to SIU | No LLM in the server; text only in `untrusted_text` with a notice; writes need preview + token + human confirmation; prompt tells the AI to flag such text | `test_injection_text_only_in_untrusted` |
| T6 | Tampering | AI commits a different change than the adjuster saw | Token bound to user + tool + args hash; mismatch revokes the token; single use; 5-min expiry | `test_mismatched_token_is_revoked`, `test_expired_token_rejected`, `test_used_token_cannot_be_reused` |
| T7 | Tampering | Route to an arbitrary queue | Queue allow-list from `claims://queues`; rationale 10–500 chars | `test_unknown_queue_rejected`, `test_short_rationale_rejected` |
| T8 | Repudiation | User denies having routed a claim | Append-only audit (UPDATE blocked by trigger) with user, role, trace ID, masked args, rationale, previous/new queue; 90-day retention | `test_audit_table_is_append_only`, `test_reroute_records_previous_queue` |
| T9 | Denial of service | Flood of requests or huge bodies | Per-key rate limit (429), 1 MiB body limit (413), response cap, 5 s upstream timeout | `test_rate_limit_429`, `test_request_hardening`, `test_upstream_timeout` |
| T10 | Spoofing via browser (DNS rebinding / CSRF) | Web page posts to localhost:8000 | Origin allow-list (403); port published on 127.0.0.1 only; API key required | `test_origin_not_allowed_403` |
| T11 | Excessive agency | AI pays or denies a claim | No such tool exists | `test_no_payment_tools` |
| T12 | Container escape / persistence | Compromised process writes to the image | Non-root user, read-only root FS, `cap_drop: ALL`, `no-new-privileges` | `docker-compose.yml` review |

## Accepted risks (R1)
- **R-008:** only SSN and bank details are masked. DOB, contact and injury details are visible to users with LOB access. This is acceptable for synthetic data and must be fixed before real data is connected.
- **TR-003:** a client that auto-approves tool calls could chain preview and commit without a human. The token limits the commit to exactly what was previewed, and the audit shows the preview-to-commit timing. MCP elicitation could be added later.
- **Plain HTTP in local Docker:** traffic stays on localhost. A shared deployment needs a TLS reverse proxy (NFR-004).
- **Dev keys** are published in the README. They must never be used outside a developer machine.
