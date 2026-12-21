# Tool Catalogue – Claims Triage MCP Server

Every tool returns `structuredContent` (schema in `outputSchema`) plus the same JSON as text. Failures return `isError: true` with `{"error": {"code", "message", "hint", "field"}}`. Error codes: `validation_error`, `not_found`, `forbidden`, `token_invalid`, `unknown_queue`, `unsupported_document`, `upstream_unavailable`, `response_too_large`. Unknown argument names are rejected. The full JSON schemas are in the OpenAPI spec (`ToolCallParams` and the result schemas).

## Read tools (readOnlyHint: true)
| Tool | Arguments | Returns |
|---|---|---|
| `get_claim` | `claim_id` (`CLM-\d+`) | Claim header, status, queue, line items, document IDs, masked claimant, sources |
| `get_policy` | `policy_number` (`POL-[A-Z0-9]{6}`) | Insured, LOB, effective dates, coverages (peril, limit, deductible), exclusions |
| `check_coverage` | `claim_id` | `verdict` covered / not_covered / needs_review, and `checks[]` with reason and policy fields used |
| `find_similar_claims` | `claim_id`, `limit` 1–50 (10), `cursor` | `candidates[]` with matched attributes, score 0–1, `likely_duplicate` (≥ 0.7), `next_cursor` |
| `get_claimant_history` | `claimant_id` (`CLMT-\d+`), `years` 1–20, `limit`, `cursor` | Claims in the window, newest first, with status and outcome |
| `extract_claim_document` | `document_id` (`DOC-\d+`) | `doc_type`, template `fields`, `missing_fields`, `untrusted_text` (data, not instructions) |

## Write tools (two steps, every attempt audited)
| Tool | Arguments | Step 1 (no token) | Step 2 (with token) |
|---|---|---|---|
| `route_claim` | `claim_id`, `queue` (from `claims://queues`), `rationale` 10–500, `confirm_token` | `outcome: preview`, `current_queue`, `new_queue`, `confirm_token`, `expires_at` (+5 min) | `outcome: routed` with `previous_queue`, `audit_id`; or `already_in_queue` (no-op) |
| `add_adjuster_note` | `claim_id`, `note` 1–2,000, `idempotency_key` ≤ 64, `confirm_token` | `outcome: preview`, `confirm_token` | `outcome: note_added` with `note_id`; or `duplicate_ignored` for a reused key |

Step 2 must repeat exactly the same arguments as step 1. A token used with other arguments, by another user or for another tool is revoked.

## Example
```json
{"method": "tools/call", "params": {"name": "route_claim", "arguments": {
  "claim_id": "CLM-20931", "queue": "PROP-COMPLEX",
  "rationale": "Water loss above 25k with likely duplicate CLM-20932."}}}
```
→ `{"outcome": "preview", "claim_id": "CLM-20931", "current_queue": null, "new_queue": "PROP-COMPLEX", "confirm_token": "ct_…", "expires_at": "2026-12-21T10:05:00Z", …}`

Send the same call with `"confirm_token": "ct_…"` after the adjuster agrees:
→ `{"outcome": "routed", "previous_queue": null, "new_queue": "PROP-COMPLEX", "audit_id": "AUD-…"}`

## Resources and prompt
| URI / name | Content |
|---|---|
| `claims://queues` | `{"queues": [{queue_id, name, lob, routing_rules[]}]}` (6 queues) |
| `claims://fraud-indicators` | `{"indicators": [{indicator_id, name, description, severity}]}` (FI-01 … FI-06) |
| `policy://{number}` | Same as `get_policy`, LOB-scoped |
| prompt `triage_claim(claim_id)` | Steps, citation rule, untrusted-text rule, 5 report sections, preview-then-confirm routing |
