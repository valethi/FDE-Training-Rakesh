"""A/B experiments. Each file in experiments/ is validated offline; the live run executes every
variant over the same dataset, collects one value per item for each metric and writes
build/ab/<name>.md with the decision from common_testkit.ab.analyse.

Replace ``run_variant`` with the use case's runner (see the ai-tester worked example)."""

from __future__ import annotations

from pathlib import Path

import pytest

from common_testkit import require_env
from common_testkit.ab import analyse, load_experiment

SUITE = Path(__file__).resolve().parents[1]
EXPERIMENTS = sorted((SUITE / "experiments").glob("*.yaml"))
METRICS = ("success", "latency_ms", "cost_usd")


def run_variant(overrides: dict[str, object], dataset: Path) -> dict[str, list[float]]:
    raise NotImplementedError("run the system with these overrides over the dataset and return per-item metrics")


@pytest.mark.covers("ADR-XX")
@pytest.mark.parametrize("path", EXPERIMENTS, ids=[p.stem for p in EXPERIMENTS])
def test_experiment_definition_is_valid(path: Path):
    experiment = load_experiment(path)
    assert {experiment.primary.metric, *(g.metric for g in experiment.guardrails)} <= set(METRICS)


@pytest.mark.live
@pytest.mark.covers("ADR-XX")
@pytest.mark.parametrize("path", EXPERIMENTS, ids=[p.stem for p in EXPERIMENTS])
def test_run_experiment(path: Path):
    dataset = Path(require_env("AB_DATASET"))
    experiment = load_experiment(path)
    results = {name: run_variant(overrides, dataset) for name, overrides in experiment.variants.items()}
    report = analyse(experiment, results)
    out = SUITE / "build" / "ab"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{experiment.name}.md").write_text(report.to_markdown(), encoding="utf-8")
