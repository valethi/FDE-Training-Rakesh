# {{name}}

{{description}}

Built from the implementation plan in [`docs/use-cases/{{name}}/plan/`](../../docs/use-cases/{{name}}/plan/).

## Build and test

```bash
./gradlew :apps:{{name}}:check        # lint, type check, unit tests (coverage >= 80%)
./gradlew :apps:{{name}}:dockerBuild  # container image {{name}}:dev
```

## Module map

| Module | HLSA component | Plan tasks |
|--------|----------------|------------|

## Configuration

| Variable | Default | Purpose |
|----------|---------|---------|

## Traceability

See the generated [`TRACEABILITY.md`](TRACEABILITY.md).
