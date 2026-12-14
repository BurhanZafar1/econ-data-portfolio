"""Known answer tests for the volatility functions."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from crush_margin.volatility import (
    annualized_volatility,
    block_bootstrap_interval,
    decade_label,
    equal_variance_test,
    first_autocorrelation,
    load_crops,
    log_returns,
    volatility_by_decade,
    volatility_ratio_interval,
)

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def months(start: str, n: int) -> pd.DatetimeIndex:
    return pd.date_range(start, periods=n, freq="MS")


def simulated_prices(sigma_pct: float, n: int, seed: int, start: str = "2000-01") -> pd.Series:
    """Price whose monthly log change is independent normal with standard deviation sigma_pct."""
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, sigma_pct / 100, n)
    return pd.Series(100 * np.exp(np.cumsum(steps)), index=months(start, n))


def test_log_return_of_a_doubling_price():
    prices = pd.Series([1.0, 2.0, 4.0, 2.0], index=months("2000-01", 4))
    r = log_returns(prices)
    assert len(r) == 3
    assert r.index[0] == pd.Timestamp("2000-02-01")
    np.testing.assert_allclose(r.to_numpy(), 100 * np.log(2) * np.array([1, 1, -1]))


def test_log_returns_reject_non_positive_prices():
    with pytest.raises(ValueError):
        log_returns(pd.Series([1.0, 0.0, 2.0], index=months("2000-01", 3)))


def test_annualized_volatility_by_hand():
    # Changes of +1 and -1: mean 0, sum of squares 4, sample variance 4/3.
    r = np.array([1.0, -1.0, 1.0, -1.0])
    assert annualized_volatility(r) == pytest.approx(np.sqrt(4 / 3) * np.sqrt(12))
    with pytest.raises(ValueError):
        annualized_volatility(np.array([1.0]))


def test_volatility_does_not_depend_on_the_price_unit():
    prices = simulated_prices(5.0, 200, seed=1)
    a = annualized_volatility(log_returns(prices))
    b = annualized_volatility(log_returns(prices * 36.74))  # any change of unit
    assert a == pytest.approx(b)


def test_first_autocorrelation_of_an_alternating_series():
    assert first_autocorrelation(np.array([1.0, -1.0] * 10)) == pytest.approx(-1.0)


def test_monthly_averages_of_a_daily_random_walk_show_the_working_effect():
    # Working (1960): changes in averages of m steps of a random walk have
    # variance (2m^2 + 1) / (3m^2) of the end of period change (about 2/3)
    # and first autocorrelation (m^2 - 1) / (2 (2m^2 + 1)) (about 0.25).
    days, n_months = 21, 20000
    rng = np.random.default_rng(7)
    walk = np.cumsum(rng.normal(0, 1, days * n_months)).reshape(n_months, days)
    averaged = np.diff(walk.mean(axis=1))
    month_end = np.diff(walk[:, -1])
    assert first_autocorrelation(averaged) == pytest.approx((days**2 - 1) / (2 * (2 * days**2 + 1)), abs=0.02)
    assert averaged.var() / month_end.var() == pytest.approx((2 * days**2 + 1) / (3 * days**2), abs=0.03)


def test_decade_label():
    assert decade_label(pd.Timestamp("1999-12-01")) == "1990s"
    assert decade_label(pd.Timestamp("2000-01-01")) == "2000s"
    assert decade_label(pd.Timestamp("2026-10-01")) == "2020s"


def test_bootstrap_interval_covers_a_known_volatility_and_repeats_with_the_seed():
    r = log_returns(simulated_prices(5.0, 600, seed=2))
    low, high = block_bootstrap_interval(r, seed=3)
    truth = 5.0 * np.sqrt(12)
    assert low < truth < high
    assert low < annualized_volatility(r) < high
    assert (low, high) == block_bootstrap_interval(r, seed=3)
    assert (low, high) != block_bootstrap_interval(r, seed=4)


def test_bootstrap_interval_is_wider_at_a_higher_level():
    r = log_returns(simulated_prices(5.0, 240, seed=5))
    low90, high90 = block_bootstrap_interval(r, level=0.90)
    low99, high99 = block_bootstrap_interval(r, level=0.99)
    assert low99 < low90 < high90 < high99


def test_bootstrap_rejects_bad_arguments():
    r = np.arange(10.0)
    with pytest.raises(ValueError):
        block_bootstrap_interval(r, block=11)
    with pytest.raises(ValueError):
        block_bootstrap_interval(r, block=0)
    with pytest.raises(ValueError):
        block_bootstrap_interval(r, level=1.0)


def test_volatility_by_decade_on_a_price_that_is_calm_then_wild():
    calm = simulated_prices(2.0, 120, seed=8, start="2000-01")
    steps = np.random.default_rng(9).normal(0, 0.06, 120)
    wild = pd.Series(calm.iloc[-1] * np.exp(np.cumsum(steps)), index=months("2010-01", 120))
    table = volatility_by_decade(pd.concat([calm, wild]).to_frame("x"), draws=500).set_index("decade")
    assert list(table.index) == ["2000s", "2010s"]
    # The first month of the data has no change; the change into 2010-01 belongs to the 2010s.
    assert table.loc["2000s", "months"] == 119
    assert table.loc["2010s", "months"] == 120
    assert table.loc["2000s", "first_month"] == "2000-02"
    assert table.loc["2000s", "volatility_pct_per_year"] == pytest.approx(2 * np.sqrt(12), rel=0.15)
    assert table.loc["2010s", "volatility_pct_per_year"] == pytest.approx(6 * np.sqrt(12), rel=0.15)
    assert table.loc["2000s", "interval_high"] < table.loc["2010s", "interval_low"]


def test_equal_variance_test_separates_equal_from_unequal():
    rng = np.random.default_rng(10)
    labels = pd.Series(["a"] * 150 + ["b"] * 150)
    same = pd.Series(rng.normal(0, 1, 300))
    different = pd.Series(np.concatenate([rng.normal(0, 1, 150), rng.normal(0, 3, 150)]))
    assert equal_variance_test(same, labels)["p_value"] > 0.05
    assert equal_variance_test(different, labels)["p_value"] < 0.001
    with pytest.raises(ValueError):
        equal_variance_test(same, pd.Series(["a"] * 300))


def test_volatility_ratio_interval():
    rng = np.random.default_rng(11)
    low_vol, high_vol = rng.normal(0, 1, 400), rng.normal(0, 2, 400)
    out = volatility_ratio_interval(high_vol, low_vol)
    assert out["ratio"] == pytest.approx(high_vol.std(ddof=1) / low_vol.std(ddof=1))
    assert out["interval_low"] < 2.0 < out["interval_high"]
    assert out["interval_low"] > 1.0
    same = volatility_ratio_interval(low_vol[:200], low_vol[200:])
    assert same["interval_low"] < 1.0 < same["interval_high"]


def test_committed_crop_files_form_a_complete_panel():
    prices = load_crops(RAW)
    assert list(prices.columns) == ["soybeans", "corn", "wheat"]
    assert prices.index.min() == pd.Timestamp("1992-01-01")
    assert len(prices) == len(pd.date_range(prices.index.min(), prices.index.max(), freq="MS"))
    assert (prices > 0).all().all()
