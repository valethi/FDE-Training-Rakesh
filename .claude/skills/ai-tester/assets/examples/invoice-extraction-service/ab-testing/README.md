# invoice-extraction-service: A/B experiments

Configuration experiments that inform design decisions; each file in [`experiments/`](experiments/) names its hypothesis and the ADR or NFR it informs.

| Experiment | Variants | Primary | Guardrails | Informs |
|------------|----------|---------|------------|---------|
| `model-opus-vs-sonnet` | `claude-opus-5-5` vs `claude-sonnet-5-5` | valid rate | cost (no regression), latency (≤ 25%) | ADR-07, GD-01 |
| `effort-medium-vs-high` | effort `medium` vs `high` | valid rate | cost (≤ 50%), latency (≤ 50%) | NFR-01, NFR-05 |

```bash
AB_DATASET=/data/ab-invoices ANTHROPIC_API_KEY=<eval key> ./gradlew :qe:ab-testing:invoice-extraction-service:abTest
```

Size the dataset first with `common_testkit.stats.sample_size_two_proportions` (about 450 invoices per variant to see a 5-point lift from 90%). Reports: `build/ab/<experiment>.md` with the decision (`adopt B`, `keep A` or `inconclusive`). Experiment-file validation runs without a key.
