import pytest

from common_testkit.stats import bootstrap_diff_ci, mann_whitney_u, sample_size_two_proportions, two_proportion_z_test


def test_z_test_matches_textbook_example():
    # 45/100 vs 60/100: pooled p = 0.525, z = 0.15 / 0.07062 = 2.124, p = 0.0337
    r = two_proportion_z_test(45, 100, 60, 100)
    assert r.statistic == pytest.approx(2.124, abs=1e-3)
    assert r.p_value == pytest.approx(0.0338, abs=1e-3)
    assert r.effect == pytest.approx(0.15)
    assert r.ci_low < 0.15 < r.ci_high
    assert r.significant()


def test_identical_rates_are_not_significant():
    r = two_proportion_z_test(10, 10, 10, 10)
    assert r.p_value == 1.0
    assert not r.significant()


@pytest.mark.parametrize("args", [(1, 0, 1, 1), (5, 4, 1, 1), (-1, 3, 1, 1)])
def test_z_test_rejects_impossible_counts(args):
    with pytest.raises(ValueError):
        two_proportion_z_test(*args)


def test_mann_whitney_detects_shift_and_handles_ties():
    a = [10, 11, 12, 12, 13, 14, 15, 15, 16, 17]
    b = [v + 10 for v in a]
    r = mann_whitney_u(a, b)
    assert r.effect == 1.0
    assert r.p_value < 0.001
    same = mann_whitney_u([1, 1, 1], [1, 1, 1])
    assert same.p_value == 1.0
    with pytest.raises(ValueError):
        mann_whitney_u([], [1])


def test_bootstrap_is_reproducible_and_brackets_the_difference():
    a = [1.0, 2.0, 3.0, 4.0, 5.0] * 4
    b = [v + 2 for v in a]
    diff, low, high = bootstrap_diff_ci(a, b, iterations=2000)
    assert diff == pytest.approx(2.0)
    assert low <= 2.0 <= high
    assert bootstrap_diff_ci(a, b, iterations=2000) == (diff, low, high)
    with pytest.raises(ValueError):
        bootstrap_diff_ci([], b)


def test_sample_size_for_five_point_lift_from_ninety_percent():
    n = sample_size_two_proportions(0.90, 0.05)
    assert 400 < n < 500
    with pytest.raises(ValueError):
        sample_size_two_proportions(0.98, 0.05)
