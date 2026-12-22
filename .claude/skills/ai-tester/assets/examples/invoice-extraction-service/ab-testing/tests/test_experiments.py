"""A/B experiments on configuration variants (model, effort, prompt version).

Each variant runs the real pipeline in-process with its Settings overrides over the same
invoices (``AB_DATASET``), using the eval key (``ANTHROPIC_API_KEY``, SC-11). Per-invoice
metrics: ``valid`` (0/1), ``cost_usd`` and ``latency_ms`` from the usage ledger. The report goes
to ``build/ab/<experiment>.md``; the decision informs the ADR, so the test fails only when the
experiment itself is broken (too little data, errors), not when B loses.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from common_testkit import require_env
from common_testkit.ab import Experiment, analyse, load_experiment
from invoice_extraction_service import wiring
from invoice_extraction_service.config import Settings, load_settings
from invoice_extraction_service.domain.models import Outcome
from invoice_extraction_service.services.ingestion import list_inputs

SUITE = Path(__file__).resolve().parents[1]
EXPERIMENTS = sorted((SUITE / "experiments").glob("*.yaml"))
METRICS = ("valid", "cost_usd", "latency_ms")


def run_variant(overrides: dict[str, object], invoices: list[Path], out: Path) -> dict[str, list[float]]:
    settings = load_settings(**overrides)
    pipeline = wiring.build_pipeline(settings, out)
    result = asyncio.run(pipeline.run(invoices))
    errors = [o.file_name for o in result.outcomes if o.outcome == Outcome.ERROR]
    assert not errors, f"API errors invalidate the experiment: {errors}"
    latency: dict[str, float] = {}
    for line in next((out / "logs").glob("usage-*.jsonl")).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        latency[row["source_sha256"]] = latency.get(row["source_sha256"], 0) + row["latency_ms"]
    return {
        "valid": [1.0 if o.outcome == Outcome.VALID else 0.0 for o in result.outcomes],
        "cost_usd": [float(o.usage.cost_usd) for o in result.outcomes],
        "latency_ms": [latency.get(o.source.sha256, 0.0) if o.source else 0.0 for o in result.outcomes],
    }


@pytest.mark.covers("ADR-07", "NFR-05", "NFR-01")
@pytest.mark.parametrize("path", EXPERIMENTS, ids=[p.stem for p in EXPERIMENTS])
def test_experiment_definition_is_valid(path: Path):
    experiment = load_experiment(path)
    fields = set(Settings.model_fields)
    for name, overrides in experiment.variants.items():
        unknown = set(overrides) - fields
        assert not unknown, f"variant {name} sets unknown settings {unknown}"
        load_settings(**overrides)  # bounds and price table checked, no API call
    assert {experiment.primary.metric, *(g.metric for g in experiment.guardrails)} <= set(METRICS)


@pytest.mark.live
@pytest.mark.needs_task("T-015")
@pytest.mark.covers("ADR-07", "NFR-05", "NFR-01")
@pytest.mark.parametrize("path", EXPERIMENTS, ids=[p.stem for p in EXPERIMENTS])
def test_run_experiment(path: Path, tmp_path: Path):
    dataset = Path(require_env("AB_DATASET"))
    require_env("ANTHROPIC_API_KEY")
    experiment: Experiment = load_experiment(path)
    invoices, _ = list_inputs(dataset)
    assert len(invoices) >= experiment.min_samples, f"{dataset} has {len(invoices)} invoices"
    results = {
        name: run_variant(overrides, invoices, tmp_path / name) for name, overrides in experiment.variants.items()
    }
    report = analyse(experiment, results)
    out = SUITE / "build" / "ab"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{experiment.name}.md").write_text(report.to_markdown(), encoding="utf-8")
    assert report.samples["A"] == report.samples["B"] == len(invoices)
