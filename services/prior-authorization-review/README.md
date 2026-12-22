# Prior-Authorization Review Service

Reviews prior-authorization (PA) cases with Claude and produces a recommendation backed by verbatim quotes. A clinician must sign off every recommendation. Prompts are versioned like regulated code.

Design documents are in `docs/prior-authorization-review/` at the repository root: requirements v0.2, HLSA, OpenAPI spec and implementation plan. The threat model is in [`docs/threat-model.md`](docs/threat-model.md).

> **Synthetic data only.** Do not submit real PHI until a BAA with the model provider and hosting is signed and Compliance has reviewed HIPAA and payer/CMS audit rules (requirements Q-005).

## How a case is reviewed
1. **Intake check:** the request must name the service, the payer and a patient reference (else `unsupported`), and at least one policy and one record must be attached (else `missing_documents`). Both checks happen before any model call.
2. **Policy subagent:** called once per policy, with the document first and the question last; the policy block carries `cache_control`. It extracts criteria with verbatim quotes. Long policies are split by section and the results merged (map-reduce).
3. **Records subagent:** called once per record. For each criterion it returns supporting or contradicting quotes, or "no evidence".
4. **Verbatim check:** every quote must appear in its source document; any that don't are dropped and logged.
5. **Borderline rule (code):** a case is borderline if a criterion has conflicting evidence, or if some criteria are supported while others have none.
6. **Decision step:** it assesses each criterion (met / not met / insufficient) citing quote IDs. Borderline cases get adaptive thinking at effort `high`; clear-cut cases get no thinking (`between_tools`) at effort `medium`. An invalid citation triggers one regeneration, and anything still unsupported is flagged for the clinician.
7. **Outcome (code):** all met gives `approve`, any not met gives `deny`, and anything else gives `pend`.
8. **Sign-off:** the case is `pending_signoff` until a clinician accepts, modifies or overrides it. Modify and override need a reason. Every step is written to an append-only audit trail with the prompt versions, model ID and thinking flag.

### Differences from the source design (requirements v0.2 §17.2)
| ID | Change |
|---|---|
| D-001 | Default model `claude-sonnet-5-5`, the current model that can turn thinking fully off |
| D-002 | Thinking gate uses `adaptive` vs `between_tools` plus effort; `budget_tokens` is rejected by current models |
| D-003 | JSON through structured outputs (`output_config.format`); no forced tool choice or prefill |
| D-004 | The outcome is derived in code from per-criterion assessments, because sampling settings can't be fixed |
| D-005 | Client-side thread compaction (summary + last N turns + case memory), with thinking off in threads |
| D-006 | Server-side refusal fallback on; a failure leaves the case in `error`, never with a partial recommendation |

## Setup and tests (offline, no API key)
```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"            # Windows; .venv/bin/pip on macOS/Linux
.venv/Scripts/python -m pytest
pa-review eval --offline --runs 3                # regression set through the pipeline with a scripted fake model
```

## Live use (makes Claude API calls)
```bash
export ANTHROPIC_API_KEY=...                     # or `ant auth login`
pa-review run-case regression/cases/01-mri-clear-approve.json
pa-review eval --runs 3                          # live regression run: pass rate, consistency, p95 latency
```

## HTTP API (Docker)
```bash
cp .env.example .env                             # set ANTHROPIC_API_KEY
docker compose up --build -d                     # http://localhost:8090
curl http://localhost:8090/health
```
Dev keys (fictional, local only):

| Key | User | Role |
|---|---|---|
| `dev-key-intake` | intake.lee | intake |
| `dev-key-clinician` | dr.patel | clinician |
| `dev-key-clinician-2` | dr.okoro | clinician |
| `dev-key-auditor` | audit.kim | auditor |

Endpoints:

| Endpoint | Role | Purpose |
|---|---|---|
| `POST /v1/cases` | intake | Submit a case |
| `GET /v1/cases/{id}` | any | Read a case |
| `POST /v1/cases/{id}/signoff` | clinician | Accept, modify or override |
| `POST /v1/cases/{id}/messages` | clinician | Ask a follow-up question |
| `GET /v1/cases/{id}/audit` | auditor | Read the audit trail |

Errors are RFC 9457 problem details. Contract: `docs/prior-authorization-review/api/prior-authorization-review-openapi.yaml`.

## Prompt change control
```bash
# 1. author a new version and CHANGELOG entry
cp -r prompts/decision/1.0.0 prompts/decision/1.1.0   # edit prompt.md / examples.md, add "## 1.1.0" to CHANGELOG.md
pa-review registry add decision 1.1.0 --author alice
# 2. evaluate the candidate (live) and release it: the approver must not be the author
pa-review eval --runs 3 --use decision=1.1.0 --out eval-results.json
pa-review registry release decision 1.1.0 --approver bob --results eval-results.json   # candidate at 5%
pa-review registry promote decision 50 --actor alice
pa-review registry promote decision 100 --actor alice
# 3. roll back without a code change
pa-review registry rollback decision --actor oncall
pa-review registry status
```
The gate requires a 100% pass rate and 100% consistency on the regression set. `ci/prompt-gate.example.yml` shows the same checks as a pull-request workflow.

**The baseline prompts (1.0.0) have only been tested offline.** Run `pa-review eval --runs 3` with an API key before serving real cases. Their `pass_rate` in `prompts/registry.json` stays `null` until you do.

## Configuration
`PA_MODEL`, `PA_EFFORT_CLEAR` (≤ high), `PA_EFFORT_BORDERLINE`, `PA_MAX_TOKENS`, `PA_POLICY_CHUNK_CHARS`, `PA_THREAD_COMPACT_CHARS`, `PA_THREAD_KEEP_TURNS`, `PA_PROMPTS_DIR`, `PA_DB_PATH`, `PA_API_KEYS_FILE`, `PA_REFUSAL_FALLBACK`. Defaults are in `.env.example` and `src/pa_review/config.py`.

## Quality gate
`scripts/check.sh` or `scripts/check.ps1`: ruff, pytest, the offline eval, and `docker build` when Docker is present.
