# Python Engineering Standards (ai-developer)

## Contents
1. From plan to code
2. Structure inside an app
3. What belongs in libs/
4. Coding rules
5. HTTP APIs: contract first
6. Security coding rules
7. Unit tests
8. Definition of done per task

---

## 1. From plan to code

| Plan section | Becomes |
|--------------|---------|
| 4.1 Repository layout, 4.2 technology | Package layout and pinned dependencies (adapt the plan's layout to the mono-repo layout: the app is `apps/<use-case>`, reusable parts go to `libs/`) |
| 4.3 Configuration | One `Settings` model (pydantic-settings) with the same keys, defaults and bounds |
| 5 Work breakdown (`work-items.json`) | The order of work: topological order of in-scope tasks; each task's `done_when` becomes at least one unit test |
| 6 Component implementation guide | Modules, interfaces (signatures), key logic and edge cases, controls, unit test cases |
| 7 API implementation + OpenAPI spec | Routes, pydantic request/response models, error mapping |
| 8 Security implementation | Controls the code must implement in this milestone (phase ≤ current) |
| 9 Data and models | Domain models, storage formats |
| 13 Gating decisions | Build to the stated default, behind configuration where the plan says so |

If the plan and the API spec or HLSA disagree, follow the more specific document (API spec for the contract, security architecture for controls) and record the difference in the reply.

## 2. Structure inside an app

Ports and adapters, so the domain stays testable without I/O:

```
src/<package>/
├── domain/          # pure models, value objects, rules, reason codes: no I/O, no frameworks except pydantic
├── ports.py         # typing.Protocol interfaces the services depend on (storage, LLM, clock, ledger)
├── services/        # use cases / orchestration: call ports, never concrete adapters
├── adapters/        # outbound implementations: LLM client, file/S3 storage, DB, HTTP clients
├── api/             # inbound HTTP (FastAPI): app factory, routes, error mapping, auth dependency
├── cli.py           # inbound CLI (argparse), if the plan has one
├── config.py        # Settings (pydantic-settings), loaded once at the edge and passed in
└── wiring.py        # builds the object graph from Settings (the only place that picks adapters)
```

- Map every HLSA component to a module; list the map in the app README ("Module map").
- Dependencies point inwards: `api`/`cli` → `services` → `domain` and `ports`; `adapters` implement `ports`. The domain never imports adapters, frameworks or config.
- Inject time (`Clock` protocol) and randomness where results depend on them, so tests are deterministic.

## 3. What belongs in libs/

Put code in `libs/common-<concern>` when it has **no use-case vocabulary** and is a platform concern another app would need. Typical libraries:

| Library | Contents |
|---------|----------|
| `common-logging` | JSON log formatter, field allow-list, redaction filter, `configure_logging()` |
| `common-config` | Base settings class, bounded types, config hash |
| `common-storage` | `ObjectStore` protocol, local filesystem and S3 adapters, atomic writes |
| `common-api` | FastAPI helpers: RFC 9457 problem responses and exception handlers, API-key auth dependency, health router |
| `common-llm` | Thin wrapper over the provider SDK: retries, timeouts, usage capture, base-URL override |

Rules: a library has its own unit tests (coverage ≥ 80%) and a small public API exported from `__init__.py`; it depends only on other `common-*` libraries and third-party packages; changing its API means updating all dependents in the same change. Keep use-case rules (for example invoice reconciliation) in the app even if they look reusable. Don't create a library for one function: start in the app and extract when a second user appears or the plan names the concern as shared.

## 4. Coding rules

- Python 3.12, full type hints, `mypy --strict` clean on `src/`. No `Any` in public signatures unless the data is genuinely untyped (then validate it at the boundary).
- Pydantic v2 models at every boundary (HTTP, LLM tool output, config, files); plain dataclasses or pydantic inside the domain.
- Money and quantities: `decimal.Decimal`, never float; serialise as strings.
- Time: timezone-aware UTC `datetime`; dates as `date`.
- Errors: domain exceptions defined in the domain; translate them once at the edge (HTTP problem, CLI exit code). Never swallow exceptions silently; log with context IDs, not payloads.
- I/O: async where the service is I/O-bound (`httpx`, async SDK clients); every network call has a timeout and bounded retries.
- Logging through `common_logging`; no `print` outside CLI output.
- Configuration: only through `Settings`; read environment once at start; fail fast with a message naming the key.
- Keep functions small and pure where possible; no global mutable state; no import-time side effects.
- Format with `ruff format`; lint rules in the root `ruff.toml` must pass without blanket `noqa`.

## 5. HTTP APIs: contract first

- The OpenAPI file in `docs/use-cases/<use-case>/api/` is the contract. Pydantic models mirror its schemas with the same names and fields; discriminated unions for `oneOf` + discriminator; money as `str` patterns or `Decimal` serialised to string.
- Each route sets `operation_id` to the spec's `operationId`, the same path, method, status codes and `tags`.
- Errors are RFC 9457 `application/problem+json` with the spec's `code` values, produced by shared exception handlers (`common-api`). Override FastAPI's default 422 handler so validation errors are problems too.
- Security scheme from the spec (for example API key header) as a dependency that runs before the body is read.
- Unit test: build the app's generated OpenAPI and compare paths, methods, operationIds and status codes with the contract file.
- Serve FastAPI's docs only where the spec or requirements say so.

## 6. Security coding rules

Implement the security architecture's controls whose phase is current, and these always:
- Secrets only from environment variables or mounted files; never logged, never in exceptions or responses; redaction filter on logs.
- Test fakes that look like real keys (for example an `sk-ant-` string in a redaction test) go on a line ending with `# pragma: allowlist secret`, the detect-secrets convention that `check_code.py` also honours; anything else matching a key pattern fails the build.
- Validate input type by content (magic bytes), size and count limits before expensive work.
- Treat LLM output and documents as untrusted data: accept model output only through a strict schema; never execute or interpolate it into code, SQL, shell or file paths.
- Parameterised SQL only; no string-built queries.
- No `eval`, `exec`, `pickle`, `shell=True`, `yaml.load` without `SafeLoader`, or `tempfile.mktemp`.
- Neutralise CSV formula injection when writing spreadsheets.
- Constant-time comparison for secrets (`hmac.compare_digest`).

## 7. Unit tests

- `tests/unit/` mirrors `src/`; pytest functions named for the behaviour (`test_total_mismatch_beyond_tolerance_routes_to_review`).
- Offline: no network or cloud calls. Use fakes implementing the ports, recorded responses for SDK calls (fixtures in `tests/unit/fixtures/`), `tmp_path` for files. Integration with real containers belongs to `qe/itest` (ai-tester).
- Every task's `done_when` has at least one test; every business rule has a passing and a failing case; boundaries are parametrised (exactly at tolerance, one cent over).
- Mark tests with `@pytest.mark.covers(...)` using task, requirement, rule and control IDs.
- Coverage ≥ 80% per project (gate in Gradle); aim higher in the domain.
- Deterministic: fixed clock, seeded randomness, no sleeps.

## 8. Definition of done per task

1. Code and unit tests written; module docstrings carry `Implements:` with the task and its IDs.
2. `./gradlew :apps:<app>:check` and the `check` of every touched library pass (lint, types, tests, coverage).
3. `check_code.py` passes for the scope.
4. The task's `done_when` is demonstrably met by a named test, or, if it needs infrastructure or a running environment, the reply says which ai-tester or ai-devops work will prove it.
