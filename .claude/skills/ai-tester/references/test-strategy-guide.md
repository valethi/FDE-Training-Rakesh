# QE Test Strategy Guide

How to turn an implementation plan into the four QE suites. Read it before designing tests.

## Contents
1. What each suite is for
2. From the plan to tests
3. Integration suite (itest)
4. End-to-end suite (e2e)
5. Non-functional suite (nft)
6. A/B suite (ab-testing)
7. Markers, gates and waivers
8. Test data
9. How CI runs the suites
10. Review checklist

---

## 1. What each suite is for

| Suite | Question it answers | System under test | Talks to | Runs |
|-------|--------------------|--------------------|----------|------|
| unit (in `apps/`, by ai-developer) | Is each unit right? | functions and classes | fakes only | every commit (`check`) |
| `itest` | Do our components work with real protocols? | the app **in-process** | Testcontainers: WireMock for external HTTP APIs, LocalStack for AWS, Postgres | every PR (Docker runner) |
| `e2e` | Does the deployed system meet its acceptance criteria and API contract? | a **running environment** (`BASE_URL`) | HTTP API and installed commands only (black box) | after each deploy to dev/test; smoke on pre-prod/prod |
| `nft` | Does it meet its NFR numbers under load and failure? | a running environment | HTTP, Locust | pre-prod: smoke profile per deploy, full profile before release |
| `ab-testing` | Is variant B better than A on the metric that matters? | the app with configuration variants | real dependencies (live) | on demand, when a decision needs evidence |

Do not duplicate: a rule already proven by a unit test is not re-proven end to end. Higher suites prove wiring, protocols, deployment and numbers.

## 2. From the plan to tests

Read these, in order:

1. **Plan section "Test Strategy"**: test levels, test data, and the **acceptance mapping** table (criterion → test → task → milestone). Every ID in the criterion column must end up in a `covers(...)` marker.
2. **Milestone exit criteria** (`work-items.json` → `milestones[].exit_criteria`): one test per exit criterion, marked `covers("EXIT-M<n>")`, or a waiver if it is verified by a person or by ai-devops (CI matrix, infrastructure).
3. **NFRs**: each NFR with a measurable target gets a check where it can be measured: latency and availability in `nft` (thresholds traced to the NFR), security behaviour (no secrets in logs, auth) in `itest`/`e2e`, accuracy and cost in `e2e` live runs or `ab-testing`.
4. **API spec**: every `operationId` is covered by a contract test in `e2e`.
5. **Security architecture**: controls with a verification method of "test" (SC-nn) become itest/e2e tests; mark them `covers("SC-nn")`.
6. **The code that exists** (`apps/<use-case>/TRACEABILITY.md` or the `Implements:` markers): tests for unbuilt tasks are still written now, gated with `needs_task`, so the suite is complete for the plan and switches on task by task.

Use the system's real interfaces as built (the code wins over the plan when names differ, e.g. a storage port the plan called `StoragePort` but the code calls `ObjectStore`). When a test targets an interface that does not exist yet, state the assumed interface in the docstring.

## 3. Integration suite (itest)

- Run the app **in-process** (call its CLI `main()` or a FastAPI `TestClient(create_app())`) and point its outbound calls at containers through the runtime-contract overrides: `<API>_BASE_URL`, `AWS_ENDPOINT_URL`, database URL. This exercises real HTTP, SDK retries, serialisation and error mapping without production credentials.
- **External HTTP APIs (including LLM APIs) → WireMock.** Register responses per test (`/__admin/mappings`), use scenarios for sequences (retry flows) and `fixedDelayMilliseconds` for timing (concurrency, timeouts), and assert on the request journal (`/__admin/requests`): body shape, headers, number of calls (SDK retries). For an LLM, build stub responses in the provider's real wire format (for Claude: `type: message`, `content` blocks, `stop_reason`, `usage`).
- **AWS → LocalStack**, pinned tag, only the services needed (`SERVICES=s3`); create buckets with `container.exec("awslocal s3 mb s3://name")`. AWS SDKs honour `AWS_ENDPOINT_URL` natively.
- **Port contract tests**: one parametrized suite per port, run against every adapter (`local` now, `s3` gated on its task). This is how adapters stay interchangeable.
- Pin every image tag in a `*_IMAGE` constant; never `latest`.
- Session-scoped container fixtures (start once), function-scoped reset (`/__admin/reset`).
- Mark Docker tests `docker`. `require_docker()` skips locally, fails in CI.

## 4. End-to-end suite (e2e)

- **Black box**: no import of the app or of `common_*` libraries other than `common_testkit`; talk HTTP to `BASE_URL`, or run the installed command as a subprocess. `check_tests.py` enforces this.
- **Smoke** (every deploy): `/health` and `/docs`; one real operation where safe.
- **Contract** with schemathesis against the OpenAPI file in `docs/use-cases/<use-case>/api/`: fuzz read operations fully; fuzz operations that spend money or change state with `GenerationMode.NEGATIVE` only, so they are rejected before doing work. One schema object per mode:
  ```python
  writes = schemathesis.openapi.from_path(SPEC).include(operation_id="extractInvoice")
  writes.config.generation.update(modes=[GenerationMode.NEGATIVE], max_examples=25)

  @writes.parametrize()
  def test_invalid_writes_are_rejected(case, target, api_key):
      case.call_and_validate(base_url=target, headers={"X-API-Key": api_key})
  ```
- **Error contract**: one test per documented status (401/413/415/422/502 …), asserting `application/problem+json`, the `status` field and no stack trace in the body.
- **Acceptance (live)**: the requirements' release criteria against ground truth; mark `live`, read datasets and keys from env (`E2E_COURSE_SET`, eval key with a spend limit).

## 5. Non-functional suite (nft)

- `thresholds.yaml`: one entry per measurable NFR target: `metric`, `max` or `min`, `source: NFR-nn`. Metric names `<scenario>_p95_ms`, `<scenario>_error_rate`, where `<scenario>` is a Locust tag.
- `tests/locustfile.py`: one tagged task per scenario; `catch_response=True` so only real failures count.
- `tests/test_load.py` runs `locust --headless --tags <scenario> --csv build/nft/<scenario>` and compares the `_stats.csv` row with the thresholds; HTML report kept for CI artefacts. Sizing from env (`NFT_USERS`, `NFT_SPAWN_RATE`, `NFT_DURATION`), so CI can run a short smoke and a full profile with the same code.
- Scenarios that spend money (an LLM call per request) are `live` and run in pre-prod only.
- **Resilience** (availability NFRs): run the load profile while deleting a pod (`kubectl delete pod` by the CI job with read-write access to pre-prod only, or a chaos tool); the error-rate threshold must still hold.
- Keep a threshold-traceability test (`every threshold names an NFR`) so the file can't drift.

## 6. A/B suite (ab-testing)

- One YAML per experiment in `experiments/`: hypothesis, `source` (the ADR or NFR it informs), variants `A` (control) and `B` as configuration overrides, one **primary** metric, **guardrails** with an allowed regression, `alpha`, `min_samples`.
- Size first: `sample_size_two_proportions(p_base, min_effect)` (e.g. ~450 per variant to detect +5 points from 90%). An underpowered experiment reports `inconclusive`, which is honest; don't lower alpha to force a result.
- Run both variants over the **same** items; collect one value per item per metric (0/1 for proportions). Analyse with `common_testkit.ab.analyse`: z-test for proportions, Mann-Whitney U for skewed continuous metrics (latency, cost).
- Decision: `adopt B`, `keep A` or `inconclusive`, written to `build/ab/<name>.md`. The test fails only when the experiment is broken (API errors, too few items), never because B lost.
- Validate every experiment file offline (variant keys are real settings, metrics known) so typos fail in `check`-time runs without spend.
- Online A/B (traffic split in production) is a deployment feature (ai-devops: Argo Rollouts or header routing); this suite supplies the analysis either way.

## 7. Markers, gates and waivers

| Marker | Meaning |
|--------|---------|
| `covers("FR-…", "NFR-…", "SC-…", "EXIT-M2", "operationId")` | what the test verifies; every test has one |
| `needs_task("T-035")` | written ahead of the feature; skipped until the app carries `Implements: T-035` (applied automatically by the testkit plugin) |
| `live` | spends money or needs real external services; runs nightly or on demand |
| `docker` | needs Testcontainers |

`qe/waivers/<use-case>.yaml` lists required IDs no test verifies, each with `reason` and `owner` (e.g. CI OS matrix → ai-devops; restore drill → SRE). Keep it short; every waiver is a reviewed decision.

## 8. Test data

- Synthetic only: generated PDFs/images, fake keys on a line marked `# pragma: allowlist secret`, made-up suppliers and IBANs. Never production documents or personal data.
- Ground truth as JSON next to the dataset (`expected.json`: file → expected outcome, extraction, reason codes).
- Large or licensed datasets live outside the repo; tests read their location from env.

## 9. How CI runs the suites

| Trigger | Command | Env |
|---------|---------|-----|
| PR (Docker runner) | `./gradlew :qe:itest:<uc>:itest` | `QE_REQUIRE_DOCKER=1` |
| After Argo CD syncs dev/test | `./gradlew :qe:e2e:<uc>:e2eTest` | `BASE_URL`, `E2E_API_KEY`, `QE_REQUIRE_TARGET=1` |
| After pre-prod sync | `./gradlew :qe:nft:<uc>:nftTest` (smoke profile) | `BASE_URL`, `NFT_*` |
| Nightly | e2e live acceptance; nft full profile | eval key with spend limit |
| Manual (`workflow_dispatch`) | `./gradlew :qe:ab-testing:<uc>:abTest` | `AB_DATASET`, eval key |

ai-devops writes these workflows; this table is the contract. JUnit XML is in `build/test-results/<task>/junit.xml`, reports in `build/nft/` and `build/ab/`.

## 10. Review checklist

- [ ] All four suites exist; `./gradlew :qe:<suite>:<uc>:check` (lint + types) passes for each.
- [ ] Every test has `covers`; `check_tests.py` 6/6; `qe/TRACEABILITY-<uc>.md` regenerated.
- [ ] e2e and nft import nothing from the app.
- [ ] Money-spending tests are `live`; contract fuzzing of write operations is negative-only.
- [ ] Every NFR threshold names its NFR; images pinned; no hard-coded hosts or secrets.
- [ ] Waivers have reasons and owners.
- [ ] Suites that can run here were run (itest with Docker, e2e/nft against a local `uvicorn`), and the reply says which could not.
