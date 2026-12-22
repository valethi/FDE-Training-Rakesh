import pytest

from common_testkit.ab import analyse, load_experiment

YAML = """
name: model-a-vs-b
hypothesis: B keeps accuracy and costs less
source: ADR-07
variants:
  A: {model: big}
  B: {model: small}
primary: {metric: valid, kind: proportion, direction: higher}
guardrails:
  - {metric: cost_usd, kind: continuous, direction: lower, max_regression: 0.1}
alpha: 0.05
min_samples: 20
"""


@pytest.fixture
def experiment(tmp_path):
    f = tmp_path / "exp.yaml"
    f.write_text(YAML)
    return load_experiment(f)


def _results(valid_a, valid_b, cost_a, cost_b):
    return {"A": {"valid": valid_a, "cost_usd": cost_a}, "B": {"valid": valid_b, "cost_usd": cost_b}}


def test_significant_primary_improvement_adopts_b(experiment):
    r = analyse(experiment, _results([1.0] * 60 + [0.0] * 40, [1.0] * 85 + [0.0] * 15, [0.03] * 100, [0.03] * 100))
    assert r.decision == "adopt B"
    md = r.to_markdown()
    assert "| valid (higher is better) | primary |" in md
    assert "**Decision:** adopt B" in md


def test_guardrail_regression_keeps_a(experiment):
    cost_a = [0.010 + i * 1e-5 for i in range(100)]
    cost_b = [0.030 + i * 1e-5 for i in range(100)]
    r = analyse(experiment, _results([1.0] * 90 + [0.0] * 10, [1.0] * 90 + [0.0] * 10, cost_a, cost_b))
    assert r.decision == "keep A"
    assert "cost_usd" in r.reason


def test_cheaper_b_with_equal_accuracy_is_inconclusive_not_a_regression(experiment):
    cost_a = [0.030 + i * 1e-5 for i in range(100)]
    cost_b = [0.002 + i * 1e-5 for i in range(100)]
    r = analyse(experiment, _results([1.0] * 90 + [0.0] * 10, [1.0] * 90 + [0.0] * 10, cost_a, cost_b))
    assert r.decision == "inconclusive"
    assert r.guardrails[0].improved


def test_worse_primary_keeps_a(experiment):
    r = analyse(experiment, _results([1.0] * 90 + [0.0] * 10, [1.0] * 50 + [0.0] * 50, [0.03] * 100, [0.03] * 100))
    assert r.decision == "keep A"
    assert "worse" in r.reason


def test_too_few_samples_is_inconclusive(experiment):
    r = analyse(experiment, _results([1.0] * 5, [0.0] * 5, [0.03] * 5, [0.03] * 5))
    assert r.decision == "inconclusive"
    assert "fewer than 20" in r.reason


def test_regression_within_allowance_is_tolerated(experiment):
    cost_a = [0.0300 + i * 1e-6 for i in range(100)]
    cost_b = [0.0320 + i * 1e-6 for i in range(100)]  # ~6.7% worse, allowance 10%
    r = analyse(experiment, _results([1.0] * 90 + [0.0] * 10, [1.0] * 90 + [0.0] * 10, cost_a, cost_b))
    assert r.decision == "inconclusive"


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("  B: {model: small}\n", "  C: {model: small}\n", "exactly A"),
        ("kind: proportion", "kind: ratio", "bad metric"),
    ],
)
def test_invalid_experiment_files_are_rejected(tmp_path, old, new, message):
    f = tmp_path / "bad.yaml"
    f.write_text(YAML.replace(old, new))
    with pytest.raises(ValueError, match=message):
        load_experiment(f)
