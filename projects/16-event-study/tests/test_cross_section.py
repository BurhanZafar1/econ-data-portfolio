import numpy as np
import pytest
from scipy import stats

from event_study.cross_section import bmp_test, cross_sectional_test, patell_test


def test_cross_sectional_matches_scipy():
    cars = np.random.default_rng(0).normal(0.01, 0.05, 40)
    result = cross_sectional_test(cars)
    expected = stats.ttest_1samp(cars, 0.0)
    assert result.statistic == pytest.approx(expected.statistic)
    assert result.p_value == pytest.approx(expected.pvalue)
    assert result.estimate == pytest.approx(cars.mean())
    assert result.n_events == 40


def test_patell_hand_worked():
    # SCARs 1, 2, -1, 2 sum to 4. With 6 degrees of freedom each the variance of a
    # SCAR is 6 / 4 = 1.5, so Z = 4 / sqrt(4 * 1.5) = 4 / sqrt(6).
    result = patell_test([1.0, 2.0, -1.0, 2.0], 6)
    assert result.statistic == pytest.approx(4 / np.sqrt(6))
    assert result.p_value == pytest.approx(2 * stats.norm.sf(4 / np.sqrt(6)))
    assert result.estimate == pytest.approx(1.0)


def test_patell_with_different_estimation_windows():
    result = patell_test([1.0, 2.0], [6, 12])
    assert result.statistic == pytest.approx(3 / np.sqrt(6 / 4 + 12 / 10))


def test_bmp_hand_worked():
    # SCARs 1, 2, 3: mean 2, sample standard deviation 1, so t = 2 / (1 / sqrt(3)).
    result = bmp_test([1.0, 2.0, 3.0])
    assert result.statistic == pytest.approx(2 * np.sqrt(3))
    assert result.p_value == pytest.approx(2 * stats.t.sf(2 * np.sqrt(3), 2))


def test_bad_input_is_rejected():
    with pytest.raises(ValueError):
        cross_sectional_test([0.1])
    with pytest.raises(ValueError):
        bmp_test([0.1, np.nan])
    with pytest.raises(ValueError):
        bmp_test([0.1, 0.1, 0.1])
    with pytest.raises(ValueError):
        patell_test([0.1, 0.2], 2)
    with pytest.raises(ValueError):
        patell_test([[0.1, 0.2]], 10)
