import numpy as np
import pytest
from scipy import stats as st

from backtest_stats import (
    deflated_sharpe,
    expected_max_sharpe,
    min_track_record_length,
    probabilistic_sharpe,
    sharpe_ratio,
    sharpe_ratio_se,
)

# Worked example in Bailey and Lopez de Prado (2014): 100 trials, variance of the annualized
# trial Sharpe ratios 1/2, five years of daily returns (1250), annualized Sharpe ratio 2.5,
# skewness -3, kurtosis 10, 250 trading days a year.
DAYS = 250
T = 1250
SR = 2.5 / np.sqrt(DAYS)
VAR = 0.5 / DAYS
SKEW, KURT = -3.0, 10.0


def test_paper_example_expected_maximum():
    sr0 = expected_max_sharpe(VAR, 100)
    assert round(sr0, 4) == 0.1132
    assert round(sr0 * np.sqrt(DAYS), 2) == 1.79


def test_paper_example_deflated_ratio_fails_at_100_trials():
    dsr = probabilistic_sharpe(SR, expected_max_sharpe(VAR, 100), T, SKEW, KURT)
    assert round(dsr, 4) == 0.9004


def test_paper_example_passes_at_46_trials_and_not_at_47():
    assert round(probabilistic_sharpe(SR, expected_max_sharpe(VAR, 46), T, SKEW, KURT), 4) == 0.9505
    assert probabilistic_sharpe(SR, expected_max_sharpe(VAR, 47), T, SKEW, KURT) < 0.95


def test_paper_example_normal_returns_pass_up_to_88_trials():
    assert probabilistic_sharpe(SR, expected_max_sharpe(VAR, 88), T) >= 0.95
    assert probabilistic_sharpe(SR, expected_max_sharpe(VAR, 89), T) < 0.95


def test_sharpe_ratio_by_hand():
    # mean 0.02, sample variance (0.01^2 + 0.01^2 + 0.03^2 + 0.03^2) / 3
    x = np.array([0.01, 0.03, -0.01, 0.05])
    assert np.isclose(sharpe_ratio(x), 0.02 / np.sqrt(0.002 / 3))


def test_sharpe_ratio_rejects_bad_input():
    with pytest.raises(ValueError):
        sharpe_ratio(np.array([0.01]))
    with pytest.raises(ValueError):
        sharpe_ratio(np.array([0.01, 0.01, 0.01]))
    with pytest.raises(ValueError):
        sharpe_ratio(np.array([0.01, np.nan, 0.02]))


def test_standard_error_with_normal_returns_is_the_textbook_formula():
    assert np.isclose(sharpe_ratio_se(0.2, 101), np.sqrt((1 + 0.5 * 0.2**2) / 100))


def test_standard_error_matches_simulation_with_normal_returns():
    rng = np.random.default_rng(11)
    x = rng.normal(0.1, 1.0, (20000, 120))
    srs = x.mean(axis=1) / x.std(axis=1, ddof=1)
    assert abs(srs.std(ddof=1) / sharpe_ratio_se(0.1, 120) - 1) < 0.03


def test_standard_error_matches_simulation_with_skewed_returns():
    # Returns are a constant minus an exponential: skewness -2, kurtosis 9, true Sharpe ratio 0.3.
    rng = np.random.default_rng(12)
    x = 1.3 - rng.exponential(1.0, (20000, 240))
    srs = x.mean(axis=1) / x.std(axis=1, ddof=1)
    se = sharpe_ratio_se(0.3, 240, -2.0, 9.0)
    assert abs(srs.std(ddof=1) / se - 1) < 0.05
    # Ignoring the skew and the fat tails would understate the error by more than a fifth.
    assert sharpe_ratio_se(0.3, 240) < 0.80 * se


def test_probabilistic_sharpe_basics():
    assert np.isclose(probabilistic_sharpe(0.2, 0.2, 100), 0.5)
    assert probabilistic_sharpe(0.2, 0.0, 400) > probabilistic_sharpe(0.2, 0.0, 100)
    # negative skew and fat tails lower the confidence in a positive ratio
    assert probabilistic_sharpe(0.2, 0.0, 100, -3.0, 10.0) < probabilistic_sharpe(0.2, 0.0, 100)


def test_min_track_record_length_is_where_the_probability_reaches_the_level():
    n = min_track_record_length(SR, 0.05, SKEW, KURT, 0.95)
    assert np.isclose(probabilistic_sharpe(SR, 0.05, n, SKEW, KURT), 0.95)
    assert min_track_record_length(0.1, 0.1) == float("inf")
    assert min_track_record_length(0.3, 0.0) < min_track_record_length(0.1, 0.0)


def test_expected_maximum_matches_simulation():
    rng = np.random.default_rng(7)
    for n_trials in (10, 50, 200):
        mc = rng.normal(0, 0.1, (40000, n_trials)).max(axis=1).mean()
        assert abs(expected_max_sharpe(0.01, n_trials) - mc) < 0.004


def test_expected_maximum_rises_with_trials_and_scales_with_dispersion():
    assert expected_max_sharpe(0.01, 10) < expected_max_sharpe(0.01, 100)
    assert np.isclose(expected_max_sharpe(0.04, 30), 2 * expected_max_sharpe(0.01, 30))
    with pytest.raises(ValueError):
        expected_max_sharpe(0.01, 1)


def test_deflated_sharpe_is_the_probabilistic_ratio_at_the_expected_maximum():
    rng = np.random.default_rng(4)
    x = rng.normal(0.01, 0.04, 300)
    trials = rng.normal(0.0, 0.05, 20)
    dsr, sr0 = deflated_sharpe(x, trials)
    assert np.isclose(sr0, expected_max_sharpe(np.var(trials, ddof=1), 20))
    assert np.isclose(dsr, probabilistic_sharpe(sharpe_ratio(x), sr0, 300, st.skew(x),
                                                st.kurtosis(x, fisher=False)))
    fewer, _ = deflated_sharpe(x, trials, n_trials=5)
    assert fewer > dsr


def test_best_of_many_useless_strategies_rarely_passes():
    # 200 studies, each trying 50 strategies with no true return over 240 months and keeping
    # the best. A plain test against zero passes the best one most of the time; the deflated
    # ratio passes it in a small share of studies.
    rng = np.random.default_rng(21)
    plain = deflated = 0
    for _ in range(200):
        r = rng.normal(0.0, 0.05, (50, 240))
        srs = r.mean(axis=1) / r.std(axis=1, ddof=1)
        best = r[srs.argmax()]
        plain += probabilistic_sharpe(srs.max(), 0.0, 240) > 0.95
        deflated += deflated_sharpe(best, srs)[0] > 0.95
    assert plain / 200 > 0.85
    assert deflated / 200 < 0.10
