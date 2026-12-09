import numpy as np
import pandas as pd
import pytest

from crush_margin.data import check_panel, load_prices
from crush_margin.margin import (
    BOARD,
    BUSHELS_PER_METRIC_TON,
    HIGH_OIL,
    ar1_half_life,
    change_decomposition,
    crush_margin,
    summary_by_period,
)


def panel(rows, start="2020-01-01"):
    index = pd.date_range(start, periods=len(rows), freq="MS")
    return pd.DataFrame(rows, columns=["soybeans", "meal", "oil"], index=index)


def test_bushels_per_metric_ton():
    assert BUSHELS_PER_METRIC_TON == pytest.approx(36.7437, abs=1e-4)


def test_margin_hand_calculation():
    # One ton of soybeans at 400 gives 44/60 ton of meal at 300 and 11/60 ton of oil at 1200.
    # Product value = 220 + 220 = 440, margin = 40 per ton = 40 / 36.7437 per bushel.
    out = crush_margin(panel([[400.0, 300.0, 1200.0]])).iloc[0]
    assert out["meal_value"] == pytest.approx(220.0)
    assert out["oil_value"] == pytest.approx(220.0)
    assert out["margin_usd_per_ton"] == pytest.approx(40.0)
    assert out["margin_usd_per_bushel"] == pytest.approx(40.0 / 36.7437, rel=1e-5)
    assert out["margin_pct_of_soybean_cost"] == pytest.approx(10.0)
    assert out["oil_share_of_product_value_pct"] == pytest.approx(50.0)


def test_margin_matches_per_bushel_arithmetic():
    # Same calculation done the trade way: meal in USD per short ton, oil in cents
    # per pound, soybeans in USD per bushel.
    soy_bu, meal_short_ton, oil_cents_lb = 10.0, 300.0, 40.0
    trade_margin = meal_short_ton * 44 / 2000 + oil_cents_lb / 100 * 11 - soy_bu
    lb_per_ton = 2204.62262
    prices = panel(
        [[soy_bu * lb_per_ton / 60, meal_short_ton * lb_per_ton / 2000, oil_cents_lb / 100 * lb_per_ton]]
    )
    assert crush_margin(prices)["margin_usd_per_bushel"].iloc[0] == pytest.approx(trade_margin)
    assert trade_margin == pytest.approx(1.0)


def test_higher_oil_yield_raises_margin_by_oil_price():
    prices = panel([[400.0, 300.0, 1200.0]])
    gain = crush_margin(prices, HIGH_OIL)["margin_usd_per_ton"] - crush_margin(prices, BOARD)["margin_usd_per_ton"]
    assert gain.iloc[0] == pytest.approx(1200.0 / 60)


def test_decomposition_sums_to_one_and_isolates_a_single_mover():
    rng = np.random.default_rng(0)
    random = panel(rng.uniform(200, 1500, size=(60, 3)))
    assert change_decomposition(random).sum() == pytest.approx(1.0)

    only_oil = panel([[400.0, 300.0, 1000.0 + 10 * k * (-1) ** k] for k in range(24)])
    shares = change_decomposition(only_oil)
    assert shares["oil"] == pytest.approx(1.0)
    assert shares["meal"] == pytest.approx(0.0)
    assert shares["soybeans"] == pytest.approx(0.0)


def test_ar1_recovers_known_process():
    rng = np.random.default_rng(1)
    rho, mean, n = 0.8, 2.0, 20000
    y = np.empty(n)
    y[0] = mean
    for t in range(1, n):
        y[t] = mean * (1 - rho) + rho * y[t - 1] + rng.normal(0, 0.1)
    fit = ar1_half_life(pd.Series(y))
    assert fit["rho"] == pytest.approx(rho, abs=0.02)
    assert fit["long_run_mean"] == pytest.approx(mean, abs=0.02)
    assert fit["half_life_months"] == pytest.approx(np.log(0.5) / np.log(rho), rel=0.1)


def test_ar1_half_life_is_nan_without_mean_reversion():
    fit = ar1_half_life(pd.Series(np.arange(50, dtype=float) ** 2))
    assert fit["rho"] > 1
    assert np.isnan(fit["half_life_months"])


def test_ar1_matches_statsmodels():
    import statsmodels.api as sm

    rng = np.random.default_rng(2)
    y = pd.Series(np.cumsum(rng.normal(size=200)) * 0.1 + rng.normal(size=200))
    fit = ar1_half_life(y)
    ols = sm.OLS(y.to_numpy()[1:], sm.add_constant(y.to_numpy()[:-1])).fit()
    assert fit["rho"] == pytest.approx(ols.params[1])
    assert fit["rho_se"] == pytest.approx(ols.bse[1])


def test_summary_by_period_splits_months():
    rows = [[400.0, 300.0, 1200.0]] * 12 + [[400.0, 300.0, 1500.0]] * 12
    table = summary_by_period(crush_margin(panel(rows)), ["2020-01", "2021-01"])
    assert list(table["months"]) == [12, 12]
    assert table["mean_margin_usd_per_bushel"].iloc[0] == pytest.approx(40 / BUSHELS_PER_METRIC_TON)
    assert table["mean_margin_usd_per_bushel"].iloc[1] == pytest.approx(95 / BUSHELS_PER_METRIC_TON)


def test_check_panel_rejects_gaps_and_bad_prices():
    good = panel([[400.0, 300.0, 1200.0]] * 4)
    check_panel(good)
    with pytest.raises(ValueError):
        check_panel(good.drop(good.index[1]))
    bad = good.copy()
    bad.iloc[2, 0] = np.nan
    with pytest.raises(ValueError):
        check_panel(bad)
    zero = good.copy()
    zero.iloc[0, 1] = 0.0
    with pytest.raises(ValueError):
        check_panel(zero)


def test_committed_raw_data_loads():
    from conftest import ROOT

    prices = load_prices(ROOT / "data" / "raw")
    assert list(prices.columns) == ["soybeans", "meal", "oil"]
    assert prices.index.min() == pd.Timestamp("1992-01-01")
    assert len(prices) >= 418
