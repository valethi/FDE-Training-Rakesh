# care-coordination-mcp-server

MCP servers for the **Care-Coordination Assistant**, built from
[`docs/care-coordination-assistant/care-coordination-assistant-requirements.md`](../../docs/care-coordination-assistant/care-coordination-assistant-requirements.md).
They are written in TypeScript with MCP SDK v2, served over Streamable HTTP (stateless, one `McpServer` per request; a JSON body or a one-response SSE stream depending on the protocol version), and protected as an OAuth 2.1 resource server.

Design documents: requirements v0.2, HLSA, OpenAPI spec and implementation plan in [`docs/care-coordination-assistant/`](../../docs/care-coordination-assistant/). The threat model is in [`docs/threat-model.md`](docs/threat-model.md).

> **Status: reference implementation using mock source systems.** EHR A, EHR B, the three scheduling systems and the referral platform are in-memory mocks holding fictional patients (`src/systems/mock.ts`). Do not connect real PHI until the production items at the end of this file are done.

## Architecture

```mermaid
flowchart LR
    APP[Coordinator app + Claude<br/>MCP host] -- "Bearer token (aud = EHR)" --> EHR[ehr-mcp-server<br/>read-only]
    APP -- "Bearer token (aud = Scheduling)" --> SCH[scheduling-mcp-server<br/>read-only]
    APP -- "Bearer token (aud = Care Actions)" --> CA[care-actions-mcp-server<br/>proposals only]
    APPROVER[Approver UI] -- "care.approve token<br/>/approvals API (not MCP)" --> CA
    EHR --> A[EHR A] & B[EHR B]
    SCH --> S[SCHED_1..3]
    CA -- "after approval: executor<br/>proposer's own token + idempotency key" --> S & R[Referral platform]
    V[(Token vault)] -.per-user token per system.-> EHR & SCH & CA
    EHR & SCH & CA -.every call.-> LOG[(Hash-chained audit log)]
```

| Server | Port | Token scope | Tools | Resources | Prompts |
|---|---|---|---|---|---|
| `ehr` | 3101 | `ehr.read` | `ehr_list_recent_discharges`, `ehr_get_patient_summary` | `ehr://patients/{patient_id}/summary` (template, listed and completable) | `discharge_followup` |
| `scheduling` | 3102 | `scheduling.read` | `scheduling_find_slots` | `scheduling://catalog` | none |
| `care-actions` | 3103 | `care.read` (plus `care.propose` to propose) | `care_propose_booking`, `care_propose_referral`, `care_get_proposal`, `care_list_proposals` | none | none |

The **`discharge_followup` prompt** is the MCP form of the requirements' "discharge-summary procedure" Skill (FR-020). It embeds the patient's summary as a resource and walks Claude through these steps: read the summary → find slots → present a plan → propose actions → wait for approval.

The requirements' `book` and `refer` write tools are named `care_propose_booking` and `care_propose_referral`. Calling either one only creates a **pending proposal**. Nothing reaches a scheduling or referral system until a person with `care.approve` approves it through `POST /approvals/{id}/decision`. That endpoint is a plain HTTP API, not an MCP tool, so the model can't approve its own proposals (FR-014, BR-001).

## How the requirements are met

| Requirement | Where |
|---|---|
| FR-005/006, BR-002: EHR read-only via resources | `src/servers/ehr.ts`: no write surface is registered (the smoke test checks this) |
| FR-007: minimum necessary | `toSummary()` in `src/systems/patients.ts` drops SSN, address, phone, insurance, DOB and medications |
| FR-008: source EHR on every summary | `resolvePatient()` queries both EHRs as the user and tags `source_ehr` |
| FR-009–011: merged `find_slots`, typed schema with enums | `src/servers/scheduling.ts` |
| FR-012–016: approval-gated, idempotent writes | `src/systems/proposals.ts`: state machine, `(user, idempotency_key)` dedupe, executor passes the key downstream |
| FR-017: reads and writes separated | Writes exist only on `care-actions`; read tools are annotated `readOnlyHint: true` |
| FR-018/019: what / when / when-not / returns, no overlap | Every tool description; checked by the smoke test |
| FR-021/022, BR-003/004: per-user tokens from a vault, never exposed | `src/shared/vault.ts`: `DownstreamCredential` serialises as `[REDACTED]`; each source system enforces its own access per user |
| FR-023: OAuth 2.1 token validation | `src/shared/auth.ts` + `requireBearerAuth` with `expectedResource` (audience-bound tokens), RFC 9728 metadata |
| FR-024: allowlist and scope | Strict Zod input schemas, a per-server base scope, per-tool `care.propose`, separate `care.approve` and `audit.read` |
| FR-025, BR-007: untrusted output | `src/shared/sanitize.ts`: strips control and bidi characters, wraps text in an `<untrusted-data>` fence, flags injection-like text |
| FR-026: rotation and revocation | `DevTokenVault.rotate()` / `revoke()` (interface for the real vault) |
| FR-027–029: 10 s timeout, ≤3 retries with jitter, `isError` guidance | `src/shared/resilience.ts`, `src/shared/tooling.ts` |
| FR-030/031, NFR-009: audit everything, queryable, tamper-evident | `src/shared/audit.ts` (hash chain, secret redaction) and `GET /audit` |
| NFR-007: graceful degradation | Partial results with `unavailable_systems`; errors name the system that failed |
| R-002: error loops | Per-user rate limit for each server (`RATE_LIMIT_PER_MINUTE`) |

**FR-004 (the tool-call cap per task) is enforced by the host,** in the coordinator app's agent loop, not by these servers. The servers add a per-user rate limit as a second guard.

## Run it

```bash
npm install
npm run build
npm run smoke            # 37 end-to-end checks of the acceptance criteria, over real HTTP

# local development: all three servers in one process, sharing the mock systems
export AUTH_DEV_HS256_SECRET=$(node -e "console.log(require('crypto').randomBytes(32).toString('hex'))")
export CLOCK_TODAY=2026-12-21          # optional: makes the fixture dates line up
npm start                              # or: node dist/index.js ehr | scheduling | care-actions

# mint a development token (fictional users: coord.alice, coord.bob, approver.carol)
npm run dev-token -- coord.alice ehr "ehr.read"
npm run dev-token -- coord.alice care-actions "care.read care.propose"
npm run dev-token -- approver.carol care-actions "care.read care.approve audit.read"
```

To connect a client such as Claude Code (one entry per server, each with its own token):

```bash
claude mcp add --transport http care-ehr http://127.0.0.1:3101/mcp --header "Authorization: Bearer <ehr token>"
claude mcp add --transport http care-scheduling http://127.0.0.1:3102/mcp --header "Authorization: Bearer <scheduling token>"
claude mcp add --transport http care-actions http://127.0.0.1:3103/mcp --header "Authorization: Bearer <care-actions token>"
```

To approve a proposal as an approver:

```bash
curl -H "Authorization: Bearer <carol token>" http://127.0.0.1:3103/approvals?status=pending
curl -X POST -H "Authorization: Bearer <carol token>" -H "Content-Type: application/json" \
     -d '{"decision":"approve"}' http://127.0.0.1:3103/approvals/PR-XXXXXXXX/decision
```

To inject faults for a demo, start the server with `MOCK_FAULTS='{"SCHED_2":{"kind":"status","status":503,"times":1000}}'`.

Fixture access rules: `coord.alice` sees all five patients. `coord.bob` sees only EHR B (P-2001, P-2002). P-2001's discharge notes deliberately contain a prompt-injection line, to test AC-025.1.

## Run with Docker (local)

All three servers run in one container on the mock systems (AD-008). Ports are published on localhost only.

```bash
cp .env.docker.example .env          # then set AUTH_DEV_HS256_SECRET to 64 random hex characters
docker compose up --build -d
npm run container-check              # health, 401 problem+json, tools/list on 3101/3102/3103
```

Mint tokens for a client with the same secret: `AUTH_DEV_HS256_SECRET=<secret> npm run dev-token -- coord.alice ehr "ehr.read"`. The audit JSONL is kept in the `care-audit` volume. Stop with `docker compose down`.

## Tests and quality gate

```bash
npm test                 # unit + contract tests (node:test), then the smoke acceptance suite
npm run typecheck        # src, test and scripts
npm run eval             # answers the 10 evaluation questions through the servers -> reports/eval-results.json
npm run perf             # 50 concurrent coordinators, scheduling_find_slots p95 <= 3 s -> reports/perf-results.json
scripts/check.sh         # or scripts/check.ps1: build, typecheck, test, eval, docker build (if Docker is present)
```

HTTP errors from the approval, audit and auth paths are RFC 9457 problem details (`application/problem+json`, with a `code`). The `WWW-Authenticate` challenge on 401 is unchanged.

## Decisions in effect (requirements v0.2, §17)

These are defaults until the named owners confirm them:
- Q-001: a separate approver with `care.approve`, and no self-approval.
- Q-002: the 7-step `discharge_followup` procedure.
- Q-004: the minimum-necessary field list in `toSummary`.
- Q-005: 6-year, append-only audit.
- Q-007: slot search p95 ≤ 3 s, at least 50 concurrent coordinators.
- Q-008: a cap of 25 tool calls per task, enforced by the host.
- Q-010: `refer` writes to the referral platform, never to the EHRs.

## Evaluation

`evaluation/care-coordination-eval.xml` holds 10 read-only questions, each verified against the fixture data. Run them as `coord.alice` with `CLOCK_TODAY=2026-12-21`.

## Before production

1. **Write real adapters** for `EhrSystem`, `SchedulingSystem` and `ReferralSystem` (FHIR or vendor APIs) in place of `src/systems/mock.ts`. The servers themselves don't change (G-001). Production refuses to start with mocks unless `ALLOW_MOCK_SYSTEMS=true`.
2. **Replace `DevTokenVault`** with the real vault plus OAuth token exchange, so each call gets the user's delegated token for that system.
3. **Point `AUTH_JWKS_URL` / `AUTH_ISSUER` at the identity provider.** Have it issue tokens with `aud` = each server's public HTTPS URL and the scopes above. The dev HS256 secret is refused when `NODE_ENV=production`.
4. **Move `ProposalStore` and the audit log to durable storage.** Proposals need a database with a unique `(proposed_by, idempotency_key)` index and compare-and-set status transitions. The audit log needs append-only (WORM) storage, with the retention period from Q-005. Today both are in-process, so for multiple replicas they must be shared.
5. **Run behind TLS** and set `HOST` / `ALLOWED_HOSTS`. Public URLs must be `https` in production.
6. **Sign a BAA** with every vendor that processes PHI, including the model provider (BR-008).
7. **Confirm the defaults** recorded for Q-001 – Q-010 (requirements v0.2 §17) with their owners. Q-001 maps to `APPROVAL_ALLOW_SELF`, Q-002 to `DISCHARGE_PROCEDURE`, Q-004 to `toSummary`, Q-008 to the host call cap and Q-010 to the referral adapter.
