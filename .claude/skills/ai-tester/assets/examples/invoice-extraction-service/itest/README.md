# invoice-extraction-service: integration tests

Runs the app in-process against real HTTP and real AWS APIs started by Testcontainers:

| Container | Image (pinned) | Stands in for |
|-----------|----------------|---------------|
| WireMock | `wiremock/wiremock:3.13.0` | Claude Messages API (`ANTHROPIC_BASE_URL`) |
| LocalStack | `localstack/localstack:4.4` | Amazon S3 (`AWS_ENDPOINT_URL`) |

```bash
./gradlew :qe:itest:invoice-extraction-service:itest     # needs Docker
QE_REQUIRE_DOCKER=1 ./gradlew ...                         # CI: fail instead of skipping without Docker
```

Tests marked `needs_task("T-nnn")` are written ahead of the feature and skip until the app's code carries `Implements: T-nnn`.
Traceability: `covers(...)` markers; see `qe/TRACEABILITY-invoice-extraction-service.md`.
