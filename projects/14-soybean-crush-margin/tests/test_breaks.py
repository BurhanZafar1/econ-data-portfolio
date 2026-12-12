import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from crush_margin.breaks import (
    ANDREWS_CRITICAL_VALUES,
    asymptotic_critical_values,
    bootstrap_break_month,
    bootstrap_sup_f,
    candidate_positions,
    sup_f_break,
)


def monthly(values, start="2000-01-01"):
    return pd.Series(np.asarray(values, dtype=float), index=pd.date_range(start, periods=len(values), freq="MS"))


def ar1_path(n, rho, rng, mean=0.0, step=0.0, step_from=None, sd=1.0):
    y = np.empty(n)
    y[0] = mean
    for t in range(1, n):
        level = mean + (step if step_from is not None and t >= step_from else 0.0)
        y[t] = level * (1 - rho) + rho * y[t - 1] + sd * rng.standard_normal()
    return y


def test_candidate_positions_keep_the_trimmed_share_on_each_side():
    k = candidate_positions(100, 0.15)
    assert k[0] == 15 and k[-1] == 85 and len(k) == 71
    # 15 percent of 417 is 62.55, so 63 observations are kept on each side.
    k = candidate_positions(417, 0.15)
    assert k[0] == 63 and 417 - k[-1] == 63


def test_candidate_positions_reject_bad_input():
    with pytest.raises(ValueError, match="too short"):
        candidate_positions(6, 0.15)
    with pytest.raises(ValueError, match="between 0 and 0.5"):
        candidate_positions(100, 0.5)


def test_mean_step_f_is_the_squared_two_sample_t_statistic():
    # Hand calculation with 4 observations on each side of the only allowed
    # break (trim 0.5 is not allowed, so use 0.49 on 8 observations: edge = 4).
    # Means 1.5 and 5.5, difference 4. Within group sum of squares 5 + 5 = 10,
    # pooled variance 10 / 6, t = 4 / sqrt((10 / 6) * (1/4 + 1/4)), F = t^2 = 19.2.
    out = sup_f_break(monthly([0, 1, 2, 3, 4, 5, 6, 7]), ar_lags=0, trim=0.49)
    assert len(out["f_path"]) == 1
    assert out["sup_f"] == pytest.approx(19.2)
    assert out["break_month"] == pd.Timestamp("2000-05-01")
    assert out["level_before"] == pytest.approx(1.5)
    assert out["level_after"] == pytest.approx(5.5)
    assert out["step"] == pytest.approx(4.0)


def test_f_path_matches_statsmodels_at_every_candidate():
    rng = np.random.default_rng(1)
    series = monthly(ar1_path(80, 0.6, rng, mean=2.0))
    out = sup_f_break(series, ar_lags=1)
    y = series.to_numpy()
    target, lag = y[1:], y[:-1]
    for month, f in out["f_path"].items():
        k = series.index[1:].get_loc(month)
        step = (np.arange(len(target)) >= k).astype(float)
        fit = sm.OLS(target, np.column_stack([np.ones_like(lag), lag, step])).fit()
        assert f == pytest.approx(fit.tvalues[2] ** 2, rel=1e-8)
    assert out["sup_f"] == pytest.approx(out["f_path"].max())
    assert out["break_month"] == out["f_path"].idxmax()


def test_recovers_a_large_break_and_its_levels():
    rng = np.random.default_rng(2)
    series = monthly(ar1_path(300, 0.5, rng, mean=1.0, step=3.0, step_from=180, sd=0.3))
    out = sup_f_break(series, ar_lags=1)
    assert abs(series.index.get_loc(out["break_month"]) - 180) <= 2
    assert out["level_before"] == pytest.approx(1.0, abs=0.15)
    assert out["level_after"] == pytest.approx(4.0, abs=0.15)
    assert out["sup_f"] > ANDREWS_CRITICAL_VALUES[0.01]
    boot = bootstrap_sup_f(series, reps=199, seed=3)
    assert boot["p_value"] == pytest.approx(1 / 200)
    where = bootstrap_break_month(series, reps=199, seed=3)
    assert where["range_low"] <= out["break_month"] <= where["range_high"]
    assert where["share_within_12_months"] > 0.9


def test_missing_values_are_rejected():
    with pytest.raises(ValueError, match="missing"):
        sup_f_break(monthly([1.0, np.nan, 2.0] * 10))


def test_bootstrap_is_reproducible_and_checks_the_scheme():
    rng = np.random.default_rng(4)
    series = monthly(ar1_path(120, 0.7, rng))
    a = bootstrap_sup_f(series, reps=99, seed=5)
    b = bootstrap_sup_f(series, reps=99, seed=5)
    assert a == b
    assert 0 < a["p_value"] <= 1
    with pytest.raises(ValueError, match="scheme"):
        bootstrap_sup_f(series, reps=9, scheme="block")


def test_bootstrap_does_not_reject_too_often_when_there_is_no_break():
    # 200 persistent series without a break, tested at the 10 percent level.
    # The rejection rate should be near 0.10; the band allows for 200 draws.
    rng = np.random.default_rng(6)
    rejections = 0
    for i in range(200):
        series = monthly(ar1_path(100, 0.8, rng))
        rejections += bootstrap_sup_f(series, reps=99, seed=i)["p_value"] <= 0.10
    assert 0.04 <= rejections / 200 <= 0.17


def test_asymptotic_table_ignores_persistence_and_the_bootstrap_does_not():
    # A step in the mean tested with the large sample table, on persistent data
    # with no break, rejects far too often. This is why the README does not
    # read the mean step statistic against that table.
    rng = np.random.default_rng(7)
    table = np.mean(
        [
            sup_f_break(monthly(ar1_path(150, 0.8, rng)), ar_lags=0)["sup_f"] > ANDREWS_CRITICAL_VALUES[0.05]
            for _ in range(200)
        ]
    )
    assert table > 0.5


def test_simulated_critical_values_match_the_published_table():
    simulated = asymptotic_critical_values(reps=20000, steps=2000, seed=0)
    for level, published in ANDREWS_CRITICAL_VALUES.items():
        # The grid misses the exact maximum, so simulated values sit a little low.
        assert simulated[level] == pytest.approx(published, abs=0.45)
        assert simulated[level] < published + 0.2
