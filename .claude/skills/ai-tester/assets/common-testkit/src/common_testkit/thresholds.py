"""Non-functional thresholds, kept in a YAML file next to the suite and traced to NFR IDs.

```yaml
thresholds:
  - metric: http_p95_ms
    max: 30000
    source: NFR-03
```
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Threshold:
    metric: str
    source: str
    max: float | None = None
    min: float | None = None


@dataclass(frozen=True)
class Violation:
    threshold: Threshold
    actual: float | None

    def __str__(self) -> str:
        t = self.threshold
        bound = f"<= {t.max}" if t.max is not None else f">= {t.min}"
        return f"{t.metric} ({t.source}) must be {bound}, measured {self.actual}"


def load_thresholds(path: Path) -> list[Threshold]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    thresholds = []
    for row in data.get("thresholds", []):
        t = Threshold(metric=row["metric"], source=row["source"], max=row.get("max"), min=row.get("min"))
        if (t.max is None) == (t.min is None):
            raise ValueError(f"threshold {t.metric} needs exactly one of max or min")
        thresholds.append(t)
    return thresholds


def check_thresholds(thresholds: list[Threshold], measured: dict[str, float]) -> list[Violation]:
    """Violations, including thresholds whose metric was not measured at all."""
    violations = []
    for t in thresholds:
        actual = measured.get(t.metric)
        if actual is None or (t.max is not None and actual > t.max) or (t.min is not None and actual < t.min):
            violations.append(Violation(t, actual))
    return violations
