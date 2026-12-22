"""A/B experiments: definition, analysis and a decision a reviewer can audit.

An experiment file names a hypothesis, the requirement or ADR it informs, two variants (A is
the control), one primary metric and any guardrails:

```yaml
name: model-opus-vs-sonnet
hypothesis: Sonnet keeps the valid rate while cutting cost per invoice
source: ADR-07
variants:
  A: {model: claude-opus-5-5}
  B: {model: claude-sonnet-5-5}
primary: {metric: valid, kind: proportion, direction: higher}
guardrails:
  - {metric: cost_usd, kind: continuous, direction: lower, max_regression: 0.0}
alpha: 0.05
min_samples: 30
```

Decision rules: ``adopt B`` when the primary metric improves significantly and no guardrail
regresses significantly beyond its allowance; ``keep A`` when the primary metric is significantly
worse or a guardrail regresses; otherwise ``inconclusive`` (collect more data, see
``sample_size_two_proportions``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from statistics import fmean
from typing import Any, Literal

import yaml

from common_testkit.stats import TestResult, mann_whitney_u, two_proportion_z_test

Kind = Literal["proportion", "continuous"]
Direction = Literal["higher", "lower"]


@dataclass(frozen=True)
class Metric:
    metric: str
    kind: Kind
    direction: Direction
    max_regression: float = 0.0


@dataclass(frozen=True)
class Experiment:
    name: str
    hypothesis: str
    source: str
    variants: dict[str, dict[str, Any]]
    primary: Metric
    guardrails: list[Metric] = field(default_factory=list)
    alpha: float = 0.05
    min_samples: int = 30


def _metric(row: dict[str, Any]) -> Metric:
    if row["kind"] not in ("proportion", "continuous") or row["direction"] not in ("higher", "lower"):
        raise ValueError(f"bad metric definition: {row}")
    return Metric(row["metric"], row["kind"], row["direction"], float(row.get("max_regression", 0.0)))


def load_experiment(path: Path) -> Experiment:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if set(data["variants"]) != {"A", "B"}:
        raise ValueError(f"{path.name}: variants must be exactly A (control) and B")
    return Experiment(
        name=data["name"],
        hypothesis=data["hypothesis"],
        source=data["source"],
        variants=data["variants"],
        primary=_metric(data["primary"]),
        guardrails=[_metric(g) for g in data.get("guardrails", [])],
        alpha=float(data.get("alpha", 0.05)),
        min_samples=int(data.get("min_samples", 30)),
    )


@dataclass(frozen=True)
class MetricResult:
    metric: Metric
    mean_a: float
    mean_b: float
    test: TestResult

    @property
    def improved(self) -> bool:
        better = self.mean_b > self.mean_a if self.metric.direction == "higher" else self.mean_b < self.mean_a
        return better

    def regressed_beyond(self, alpha: float) -> bool:
        """Significantly worse by more than the metric's allowance (relative to A)."""
        if not self.test.significant(alpha) or self.improved:
            return False
        allowance = abs(self.mean_a) * self.metric.max_regression
        return abs(self.mean_b - self.mean_a) > allowance


@dataclass(frozen=True)
class Report:
    experiment: Experiment
    samples: dict[str, int]
    primary: MetricResult
    guardrails: list[MetricResult]
    decision: Literal["adopt B", "keep A", "inconclusive"]
    reason: str

    def to_markdown(self) -> str:
        e = self.experiment
        lines = [
            f"# A/B experiment: {e.name}",
            "",
            f"- **Hypothesis:** {e.hypothesis}",
            f"- **Informs:** {e.source}",
            f"- **Variants:** A = `{e.variants['A']}`, B = `{e.variants['B']}`",
            f"- **Samples:** A = {self.samples['A']}, B = {self.samples['B']}; alpha = {e.alpha}",
            f"- **Decision:** {self.decision} ({self.reason})",
            "",
            "| Metric | Role | A | B | Effect | p-value |",
            "|--------|------|---|---|--------|---------|",
        ]
        for role, result in [("primary", self.primary)] + [("guardrail", g) for g in self.guardrails]:
            lines.append(
                f"| {result.metric.metric} ({result.metric.direction} is better) | {role} | {result.mean_a:.4g} | "
                f"{result.mean_b:.4g} | {result.test.effect:.4g} | {result.test.p_value:.4f} |"
            )
        return "\n".join(lines) + "\n"


def _compare(metric: Metric, a: list[float], b: list[float]) -> MetricResult:
    if metric.kind == "proportion":
        test = two_proportion_z_test(int(sum(a)), len(a), int(sum(b)), len(b))
    else:
        test = mann_whitney_u(a, b)
    return MetricResult(metric, fmean(a), fmean(b), test)


def analyse(experiment: Experiment, results: dict[str, dict[str, list[float]]]) -> Report:
    """``results[variant][metric]`` holds one value per item (0/1 for proportions)."""
    samples = {v: len(results[v][experiment.primary.metric]) for v in ("A", "B")}
    primary = _compare(
        experiment.primary, results["A"][experiment.primary.metric], results["B"][experiment.primary.metric]
    )
    guardrails = [_compare(g, results["A"][g.metric], results["B"][g.metric]) for g in experiment.guardrails]
    regressed = [g.metric.metric for g in guardrails if g.regressed_beyond(experiment.alpha)]
    if min(samples.values()) < experiment.min_samples:
        return Report(
            experiment, samples, primary, guardrails, "inconclusive", f"fewer than {experiment.min_samples} samples"
        )
    if regressed:
        return Report(
            experiment, samples, primary, guardrails, "keep A", f"guardrail regressed: {', '.join(regressed)}"
        )
    if primary.test.significant(experiment.alpha):
        if primary.improved:
            return Report(experiment, samples, primary, guardrails, "adopt B", "primary metric improved significantly")
        return Report(experiment, samples, primary, guardrails, "keep A", "primary metric is significantly worse")
    return Report(
        experiment, samples, primary, guardrails, "inconclusive", "no significant difference in the primary metric"
    )
