"""A/B statistics in the standard library: enough to decide an experiment honestly.

- ``two_proportion_z_test`` for rates (accuracy, needs_review rate).
- ``mann_whitney_u`` for skewed continuous metrics (latency, cost per invoice).
- ``bootstrap_diff_ci`` for a confidence interval on a difference of means.
- ``sample_size_two_proportions`` to size an experiment before running it.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist, fmean

_NORMAL = NormalDist()


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # not a pytest test class

    statistic: float
    p_value: float
    effect: float
    ci_low: float
    ci_high: float

    def significant(self, alpha: float = 0.05) -> bool:
        return self.p_value < alpha


def two_proportion_z_test(success_a: int, n_a: int, success_b: int, n_b: int, alpha: float = 0.05) -> TestResult:
    """Two-sided z-test of p_b - p_a, with a Wald confidence interval on the difference."""
    if min(n_a, n_b) <= 0 or not (0 <= success_a <= n_a and 0 <= success_b <= n_b):
        raise ValueError("counts must satisfy 0 <= successes <= n and n > 0")
    p_a, p_b = success_a / n_a, success_b / n_b
    pooled = (success_a + success_b) / (n_a + n_b)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    diff = p_b - p_a
    z = 0.0 if se_pooled == 0 else diff / se_pooled
    p_value = 2 * (1 - _NORMAL.cdf(abs(z)))
    se = math.sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    margin = _NORMAL.inv_cdf(1 - alpha / 2) * se
    return TestResult(z, p_value, diff, diff - margin, diff + margin)


def mann_whitney_u(a: Sequence[float], b: Sequence[float]) -> TestResult:
    """Two-sided Mann-Whitney U with normal approximation and tie correction; effect = P(B > A)."""
    if not a or not b:
        raise ValueError("both samples need values")
    combined = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks = [0.0] * len(combined)
    tie_term = 0.0
    i = 0
    while i < len(combined):
        j = i
        while j + 1 < len(combined) and combined[j + 1][0] == combined[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1
        t = j - i + 1
        tie_term += t**3 - t
        i = j + 1
    n_a, n_b = len(a), len(b)
    r_b = sum(r for r, (_, group) in zip(ranks, combined, strict=True) if group == 1)
    u_b = r_b - n_b * (n_b + 1) / 2
    mean_u = n_a * n_b / 2
    n = n_a + n_b
    var_u = n_a * n_b / 12 * ((n + 1) - tie_term / (n * (n - 1)))
    z = 0.0 if var_u <= 0 else (u_b - mean_u) / math.sqrt(var_u)
    p_value = 2 * (1 - _NORMAL.cdf(abs(z)))
    effect = u_b / (n_a * n_b)
    return TestResult(z, p_value, effect, effect, effect)


def bootstrap_diff_ci(
    a: Sequence[float], b: Sequence[float], iterations: int = 5000, alpha: float = 0.05, seed: int = 7
) -> tuple[float, float, float]:
    """(mean(b) - mean(a), low, high) by percentile bootstrap; seeded so reports are reproducible."""
    if not a or not b:
        raise ValueError("both samples need values")
    rng = random.Random(seed)  # noqa: S311 - statistics, not security
    diffs = sorted(fmean(rng.choices(b, k=len(b))) - fmean(rng.choices(a, k=len(a))) for _ in range(iterations))
    low = diffs[int(alpha / 2 * iterations)]
    high = diffs[min(iterations - 1, int((1 - alpha / 2) * iterations))]
    return fmean(b) - fmean(a), low, high


def sample_size_two_proportions(p_base: float, min_effect: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Items per variant to detect an absolute change ``min_effect`` from ``p_base``."""
    p_new = p_base + min_effect
    if not (0 < p_base < 1 and 0 < p_new < 1) or min_effect == 0:
        raise ValueError("rates must stay inside (0, 1) and the effect must be non-zero")
    z_a = _NORMAL.inv_cdf(1 - alpha / 2)
    z_b = _NORMAL.inv_cdf(power)
    p_bar = (p_base + p_new) / 2
    top = z_a * math.sqrt(2 * p_bar * (1 - p_bar)) + z_b * math.sqrt(p_base * (1 - p_base) + p_new * (1 - p_new))
    return math.ceil((top / min_effect) ** 2)
