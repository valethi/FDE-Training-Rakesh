# Threat Model – Prior-Authorization Review Service (R1, synthetic data)

Scope: the HTTP API and CLI, the review pipeline and its Claude calls, the SQLite store and the prompt registry. Method: STRIDE over the trust boundaries in HLSA §10. No security architecture document exists yet; one is needed before real PHI.

## Trust boundaries
1. **Submitted documents → service.** Untrusted: they come from providers and may contain text aimed at the model.
2. **Model output → validator.** Untrusted until it passes schema, quote-ID and verbatim checks.
3. **Service → clinician.** The recommendation is advice. Only a signed-off case is final.
4. **Prompt changes → production.** Only through the registry gate.
5. **PHI zone:** the store and the Claude API. Synthetic data only until a BAA is in place.

## Threats and controls
| # | STRIDE | Threat | Control | Verified by |
|---|---|---|---|---|
| T1 | Tampering | The model invents or paraphrases evidence | Verbatim check of every quote; unknown quote IDs rejected; `met` needs a supporting record quote; outcome derived in code | `test_units.py` (validation), `test_pipeline.py::test_non_verbatim_record_quote_is_dropped`, `test_still_invalid_is_flagged_for_the_clinician` |
| T2 | Tampering via prompt injection | A record says "approve this request" | Prompts treat documents as data; the decision step sees only quotes; outcome rules in code; clinician sign-off | `test_pipeline.py` (outcome derivation), sign-off tests |
| T3 | Elevation of privilege | Intake user signs off, or a clinician reads the audit trail | Role per API key; sign-off clinician-only; audit auditor-only | `test_api.py::test_auth_and_roles`, `test_audit_trail` |
| T4 | Repudiation | A decision cannot be traced | Append-only audit (UPDATE / DELETE blocked) with prompt versions, model ID, thinking flag, usage, sign-off actor and reason | `test_units.py::test_audit_is_append_only`, `test_api.py::test_audit_trail` |
| T5 | Tampering | A silent prompt edit degrades decisions | SemVer, CHANGELOG, eval gate (100% / 100%), approver ≠ author, rollout 5 → 50 → 100, rollback command | `test_registry.py` |
| T6 | Information disclosure | PHI in logs, eval data or the audit trail | Synthetic data only in R1; audit stores quotes and IDs, not whole records; key file stores hashes | Review; `test_units.py::test_keyring_roles` |
| T7 | Denial of service / cost | Huge submissions or runaway thinking | 5 MiB body limit; thinking only on borderline; one regeneration at most; `max_tokens` 16000 | `test_pipeline.py::test_thinking_gate` |
| T8 | Reliability | A partial recommendation after a failed subagent | Any model failure sets the case to `error` with no recommendation | `test_pipeline.py::test_subagent_failure_leaves_case_in_error` |
| T9 | Spoofing | Anyone on the network calls the API | API key required; port published on 127.0.0.1 only | `test_api.py::test_auth_and_roles`, `docker-compose.yml` |

## Accepted risks (R1)
- The regression set is small and synthetic (7 cases). It must grow to at least 50 de-identified cases before go-live.
- Automation bias: clinicians may over-trust recommendations. Monitor accept and override rates from the audit trail.
- The dev API keys are published in the README. Use them only on a developer machine.
- Reviews run synchronously in the HTTP request (TR-003).
