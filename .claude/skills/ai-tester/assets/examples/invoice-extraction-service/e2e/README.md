# invoice-extraction-service: end-to-end tests

Black-box tests against a running environment: no import of the app.

| Variable | Needed by | Notes |
|----------|-----------|-------|
| `BASE_URL` | all | e.g. `http://localhost:8000` (local compose) or the dev/test ingress URL |
| `E2E_API_KEY` | extract endpoint tests | client key for `X-API-Key`; from the CI secret store |
| `E2E_COURSE_SET`, `ANTHROPIC_API_KEY` | live CLI acceptance | folder with `invoices/` and `expected.json`; eval key with a spend limit (SC-11) |

```bash
BASE_URL=http://localhost:8000 ./gradlew :qe:e2e:invoice-extraction-service:e2eTest
QE_REQUIRE_TARGET=1 ...   # CI: a missing BASE_URL fails instead of skipping
```

Contract tests fuzz `extractInvoice` with invalid requests only, so they never spend tokens. Tests marked `live` do.
