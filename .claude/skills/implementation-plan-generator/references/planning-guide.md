# Implementation Planning Guide

## Contents
1. What each input contributes
2. Milestones: build order
3. Epics and tasks
4. Sizing scale
5. Turning inputs into tasks
6. Component implementation guide
7. Test strategy
8. Definition of Done
9. Gating decisions and risks
10. Final checklist

---

## 1. What each input contributes

| Input | Use it for |
|-------|------------|
| Requirements | Scope and phases; Must/Should/Could; acceptance criteria (they become tests and milestone exit criteria); NFR targets (they become performance, security and quality tasks); constraints and timebox; open questions |
| HLSA | Components (C-nn) and their responsibilities and technology (one or more tasks each); runtime flows (integration and end-to-end tests); deployment and environments (infra and CI/CD tasks); ADRs (fixed decisions you build on, not re-decide); DQ-n (decisions that gate tasks) |
| Security architecture | Controls (SC-nn) with phase and verification (each becomes a task or part of one, plus a security test); residual risks and SQ-n (gating decisions); recommended HLSA updates (tasks) |
| API spec (OpenAPI) | Operations (each gets handler, validation, error mapping and contract-test tasks); schemas (models); security schemes; status codes and examples (contract tests and mocks) |

When the inputs disagree (for example the security architecture recommends a control the HLSA doesn't show), plan the stricter version and record the difference as a decision to confirm.

## 2. Milestones: build order

Build in thin vertical slices so something runs end to end early, and risk is retired first:

1. **M0 Foundations:** repository, packaging, pinned dependencies, CI with lint/type/test on the target OSes, config loading, logging skeleton, secrets handling. Nothing else can be built safely without it.
2. **M1 Walking skeleton:** the main happy path end to end with the simplest implementation of each component (for example one invoice → extraction → validation → output). Proves the integration and the riskiest external dependency.
3. **M2…Mn Capability milestones:** fill in each capability (validation rules, retry, review routing, cost reporting …) with its tests, in the order the acceptance criteria need them.
4. **Release milestone per phase:** acceptance tests for that phase's "done when", security controls for that phase, documentation, demo or release.
5. **Later phases** (API, batch, hosting) as their own milestones, each with infrastructure, security and contract tests.

Each milestone has exit criteria a reviewer can verify (a command, a test run, a demo). If the requirements set a timebox (for example a 70-minute course build), make the MVP milestones fit it and say which tasks are stretch.

## 3. Epics and tasks

- **Epic:** a capability or workstream (Foundations, Ingestion, Extraction, Validation, Output and review, Cost, API, Security hardening, Batch, Infrastructure, Quality and evaluation).
- **Task:** one engineer can finish it in at most a few days and verify it on its own. Titles are imperative and specific ("Implement CSV formula-injection escaping in index.csv"), not vague ("Work on output").
- Every task names its components, the IDs it covers, its dependencies, its size and a `done_when` that is testable.
- Put tests in the same task as the code they verify, plus separate tasks for cross-cutting suites (contract tests, evaluation harness, security tests, performance tests).

## 4. Sizing scale

Relative sizes, not hours, because team velocity is unknown at planning time:

| Size | Points | Typical scope |
|------|--------|---------------|
| XS | 1 | Config change, small script, one test |
| S | 2 | One small module or function with tests |
| M | 3 | A component's core logic with unit tests |
| L | 5 | A component with integration tests, or an external integration |
| XL | 8 | Too big: split it unless it is a timeboxed spike |

Give calendar dates only if the user supplies a start date and team size; otherwise give the order, the critical path and points.

## 5. Turning inputs into tasks

| Input item | Typical tasks |
|------------|---------------|
| HLSA component | Implement module with its interface; unit tests; wire into the pipeline |
| Must FR | Implement behaviour (often inside a component task); acceptance test from its criteria |
| NFR | Tactic task (from HLSA section 12) and a verification task (load test, grep test, CI matrix) |
| Business rule | Rule implementation with a passing and failing unit test |
| Security control | Build task in the control's phase; verification from the control's "Verification" column |
| API operation | Request/response models from schemas; handler; error mapping to problem+json; contract tests against the spec examples |
| ADR | Build on it; a task only if it needs setup (for example a capability probe) |
| DQ / SQ | A gating decision: list which tasks wait for it; optionally a spike task |
| Deployment / environment | IaC, pipeline, environment configuration, runbooks |

## 6. Component implementation guide

For each component (or tight group of components) give a short engineering brief:

- **Module / package path** and the public interface: function or class names with parameters and return types (signatures only).
- **Key logic and edge cases:** the decisions that matter, with the requirement and business-rule IDs.
- **Dependencies:** which components it calls and which libraries it uses (from the HLSA stack).
- **Security controls built here** (SC-nn) and what they require of the code.
- **Tests:** unit cases (including each acceptance criterion it owns), integration points, fixtures needed.

Keep code to signatures, config keys and short illustrative snippets; full implementations belong in the repository.

## 7. Test strategy

| Level | What | Where it runs |
|-------|------|---------------|
| Unit | Pure logic: rules, parsing, cost arithmetic, routing, redaction | Every commit, offline |
| Integration | Component boundaries with fakes for external APIs (recorded responses) | Every commit |
| Contract | API responses validated against the OpenAPI spec; spec examples used as fixtures | Every commit once the API exists |
| End-to-end / acceptance | The requirements' acceptance criteria on the real test set | Before each milestone exit |
| Evaluation (LLM systems) | Accuracy and routing against ground truth; seeded errors; prompt-injection cases | On prompt, model or schema change; before release |
| Security | Secret scanning, dependency scanning, control verifications from the security architecture | CI and before release |
| Performance | NFR latency and throughput targets | Before release of the phase that owns them |

State the test data: what exists, what must be built, and that it is synthetic or anonymised if the security architecture requires it.

## 8. Definition of Done

A task is done when: code is reviewed and merged; tests for its `done_when` pass in CI; covered requirement and control IDs are referenced in the code or tests; no new lint, type or security findings; configuration and docs are updated. A milestone is done when its exit criteria are demonstrated and its tasks are done.

## 9. Gating decisions and risks

- List every open question (Q-n, DQ-n, SQ-n) that blocks a task, with the task IDs and the date or milestone by which it must be answered. Plan a default so work can proceed, and say what changes if the answer differs.
- Carry delivery risks (not architecture risks already in the HLSA): dependency on API keys and credit, test data availability, timebox, unfamiliar libraries. Give each a mitigation task or owner.

## 10. Final checklist

- [ ] `plan_tool.py` passes: structure, dependencies, and coverage of Must FRs, NFRs, components, controls and API operations.
- [ ] Every milestone has verifiable exit criteria; the MVP fits the requirements' timebox, with stretch tasks marked.
- [ ] Every task has components, covers, size and a testable `done_when`; no XL tasks except spikes.
- [ ] Every requirement acceptance criterion maps to a test in the acceptance mapping.
- [ ] Every component has an implementation brief with interface, logic, controls and tests.
- [ ] Every API operation has model, handler, error-mapping and contract-test work.
- [ ] Gating decisions name the tasks they block and a default.
- [ ] The generated work breakdown is embedded unchanged.
