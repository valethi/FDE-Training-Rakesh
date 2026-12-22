# common-testkit

Test-only helpers shared by the `qe/` suites (written by the ai-tester skill). Never a dependency of an app.

| Module | Use |
|--------|-----|
| `plugin` | pytest plugin (auto-loaded via the `pytest11` entry point) that applies the `needs_task` gates to every test under `qe/<suite>/<use-case>/`; no conftest needed |
| `tasks` | `needs_task("T-017")` gate: a test written before its feature skips until the app's code carries `Implements: T-017` |
| `env` | `base_url()`, `require_env()`, `require_docker()`: skip locally, fail in CI (`QE_REQUIRE_DOCKER=1`, `QE_REQUIRE_TARGET=1`) |
| `thresholds` | NFR thresholds from `thresholds.yaml`, checked against measurements |
| `stats` | A/B statistics: two-proportion z-test, Mann-Whitney U, bootstrap CI, sample size |
| `repo` | repository root and app source folder discovery |
