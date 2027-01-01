"""Sizing by a variance or a volatility target: only earlier months are used, and the committed table says what the README says."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import run
from test_managed import month_ends
from test_reset import random_factor
from volman.managed import managed_returns
from volman.paper import FACTORS
from volman.target import managed_returns_target, variance_ratio, yearly_target

ROOT = Path(__file__).resolve().parents[1]


def by_hand():
    # Months 2001-09 to 2002-02, factor returns 9, 2, 8, 6, 5, 7.
    # The four months of 2001 have mean 6.25 and squared deviations 7.5625, 18.0625, 3.0625, 0.0625,
    # which add to 28.75, so their sample variance is 28.75 / 3.
    idx = month_ends("2001-09-30", 6)
    f = pd.Series([9.0, 2.0, 8.0, 6.0, 5.0, 7.0], index=idx)
    rv = pd.Series([1.0, 4.0, 2.0, 23.0, 2.3, 1.0], index=idx)
    return idx, f, rv, 28.75 / 3


def test_yearly_target_by_hand():
    _, f, _, target = by_hand()
    assert yearly_target(f, [2002], min_months=3).loc[2002] == pytest.approx(target)
    # With a window of three months: 2, 8, 6 have mean 16 / 3 and sample variance 28 / 3.
    assert yearly_target(f, [2002], min_months=3, window=3).loc[2002] == pytest.approx(28 / 3)


def test_weights_by_hand():
    idx, f, rv, target = by_hand()
    # January 2002 follows a month with variance 23 and February one with variance 2.3.
    out = managed_returns_target(f, rv, start="2002-01-01", min_months=3)
    assert list(out.index) == list(idx[4:])
    assert out["target"].tolist() == pytest.approx([target, target])
    assert out["weight"].tolist() == pytest.approx([target / 23, target / 2.3])
    assert out["managed"].tolist() == pytest.approx([5 * target / 23, 7 * target / 2.3])
    # The volatility target takes the square root of the same ratio.
    vol = managed_returns_target(f, rv, start="2002-01-01", min_months=3, power=0.5)
    assert vol["weight"].tolist() == pytest.approx([np.sqrt(target / 23), np.sqrt(target / 2.3)])
    # A cap of 1.5 binds in February only (28.75 / 6.9 is 4.17, 28.75 / 69 is 0.42).
    capped = managed_returns_target(f, rv, start="2002-01-01", min_months=3, cap=1.5)
    assert capped["weight"].tolist() == pytest.approx([target / 23, 1.5])
    assert capped["managed"].tolist() == pytest.approx([5 * target / 23, 10.5])


def test_weight_is_one_when_last_month_was_as_volatile_as_the_history():
    f, _ = random_factor(3)
    years = range(2001, 2005)
    target = yearly_target(f, years)
    # Set each month's realized variance to the target in force the year after, so the ratio is one.
    rv = pd.Series(target.reindex(f.index.shift(1, freq="ME").year).to_numpy(), index=f.index).fillna(1.0)
    for power in (1.0, 0.5):
        out = managed_returns_target(f, rv, start="2001-01-01", power=power)
        np.testing.assert_allclose(out["weight"], 1.0)
        np.testing.assert_allclose(out["managed"], out["f"])


def test_variance_target_is_the_managed_factor_with_c_equal_to_the_historical_variance():
    f, rv = random_factor(4)
    out = managed_returns_target(f, rv, start="2001-01-01")
    for year, part in out.groupby(out.index.year):
        c = f.loc[: f"{year - 1}-12-31"].var(ddof=1)
        same = managed_returns(f, rv, start=f"{year}-01-01", end=f"{year}-12-31", c=c)
        np.testing.assert_allclose(part["managed"], same["managed"])
        np.testing.assert_allclose(part["weight"], same["weight"])


@pytest.mark.parametrize("power", [1.0, 0.5])
@pytest.mark.parametrize("window", [None, 120])
def test_nothing_from_the_current_year_or_later_is_used(power, window):
    f, rv = random_factor(5)
    before = managed_returns_target(f, rv, start="1995-01-01", power=power, window=window, min_months=60)
    f2, rv2 = f.copy(), rv.copy()
    f2.loc["2002-01-01":] = f2.loc["2002-01-01":] * 3 + 1
    rv2.loc["2002-01-01":] *= 5
    after = managed_returns_target(f2, rv2, start="1995-01-01", power=power, window=window, min_months=60)
    # Everything up to December 2001 is unchanged, and so are the target for 2002 and the weight of January 2002.
    pd.testing.assert_frame_equal(before.loc[:"2001-12-31"], after.loc[:"2001-12-31"])
    assert after.loc["2002", "target"].iloc[0] == before.loc["2002", "target"].iloc[0]
    assert after.loc["2002-01", "weight"].iloc[0] == before.loc["2002-01", "weight"].iloc[0]
    # From 2003 on the target has taken in the changed months.
    assert after.loc["2003", "target"].iloc[0] != before.loc["2003", "target"].iloc[0]


def test_bad_arguments():
    f, rv = random_factor(6)
    with pytest.raises(ValueError):
        managed_returns_target(f, rv, start="2001-01-01", power=2.0)
    with pytest.raises(ValueError):
        managed_returns_target(f, rv, start="2001-01-01", cap=0.0)
    with pytest.raises(ValueError):
        managed_returns_target(f, rv, start="2030-01-01")
    with pytest.raises(ValueError):
        yearly_target(f, [1995])  # 60 earlier months, fewer than 120
    with pytest.raises(ValueError):
        yearly_target(f, [2003], window=60)


def test_variance_ratio_by_hand():
    idx = month_ends("2001-01-31", 4)
    f = pd.Series([1.0, 3.0, 5.0, 7.0], index=idx)  # sample variance 20 / 3
    rv = pd.Series([2.0, 4.0, 6.0, 8.0], index=idx)  # mean 5
    assert variance_ratio(f, rv) == pytest.approx((20 / 3) / 5)
    assert variance_ratio(f, rv, start="2001-03-01") == pytest.approx(2.0 / 7.0)


def test_on_simulated_data_the_variance_target_overshoots_and_the_volatility_target_does_less():
    # Monthly variance follows a persistent lognormal process and the realized variance measures
    # it with a little noise. There is no link between daily and monthly variance to get wrong
    # here, so the historical variance is the right level. The variance target still holds more
    # than one on average, because the mean of 1 / variance exceeds 1 / mean variance.
    ratios = {1.0: [], 0.5: []}
    weights = {1.0: [], 0.5: []}
    for seed in range(40):
        rng = np.random.default_rng(700 + seed)
        n = 600
        idx = month_ends("1970-01-31", n)
        log_var = np.zeros(n)
        for t in range(1, n):
            log_var[t] = 0.7 * log_var[t - 1] + rng.normal(0, 0.6)
        true_var = 16.0 * np.exp(log_var)
        f = pd.Series(rng.normal(0.4, np.sqrt(true_var)), index=idx)
        rv = pd.Series(true_var * rng.chisquare(21, n) / 21, index=idx)
        for power in (1.0, 0.5):
            out = managed_returns_target(f, rv, start="2000-01-01", power=power)
            ratios[power].append(out["managed"].std(ddof=1) / out["f"].std(ddof=1))
            weights[power].append(out["weight"].mean())
    assert np.mean(weights[1.0]) > 1.5
    assert np.mean(ratios[1.0]) > 1.25
    assert np.mean(weights[0.5]) < np.mean(weights[1.0])
    assert 0.9 < np.mean(ratios[0.5]) < 1.25
    assert np.mean(ratios[0.5]) < np.mean(ratios[1.0])


@pytest.fixture(scope="module")
def table():
    monthly, daily = run.load()
    return run.target_table(monthly, daily)


@pytest.fixture(scope="module")
def reset():
    monthly, daily = run.load()
    return run.reset_table(monthly, daily)


def test_statements_in_the_readme(table, reset):
    var_all, var_240, vol_all, vol_240 = (
        table.xs(rule, level="rule") for rule in ("variance_all", "variance_240", "volatility_all", "volatility_240")
    )
    fixed = reset.xs("fixed", level="rule")
    assert (table["n"] == 138).all()
    # The variance target overshoots for every factor: 1.12 to 3.02 times the factor's risk from
    # all earlier months and 1.45 to 3.12 from the last 240.
    assert var_all["sd_ratio"].min() == pytest.approx(1.12, abs=0.005) and var_all["sd_ratio"].idxmin() == "RMW"
    assert var_all["sd_ratio"].max() == pytest.approx(3.02, abs=0.005) and var_all["sd_ratio"].idxmax() == "Mkt-RF"
    assert var_240["sd_ratio"].min() == pytest.approx(1.45, abs=0.005)
    assert var_240["sd_ratio"].max() == pytest.approx(3.12, abs=0.005) and var_240["sd_ratio"].idxmax() == "Mom"
    # With c fixed the same ratios were 0.28 to 0.98.
    assert fixed["sd_ratio"].min() == pytest.approx(0.28, abs=0.005)
    assert fixed["sd_ratio"].max() == pytest.approx(0.98, abs=0.005)
    # The mean weight under the variance target is 1.5 to 3.0 and the largest weights are 5.7 to 13.3.
    assert var_all["weight_mean"].min() == pytest.approx(1.52, abs=0.005)
    assert var_all["weight_mean"].max() == pytest.approx(3.01, abs=0.005)
    assert var_all["weight_max"].min() == pytest.approx(5.71, abs=0.005)
    assert var_all["weight_max"].max() == pytest.approx(13.28, abs=0.005)
    assert var_240.loc["RMW", "weight_max"] == pytest.approx(19.43, abs=0.005)
    # Why: the mean weight is the target over the mean lagged variance times the mean of the inverse
    # variance over the inverse of the mean. The first is 0.74 to 1.17, the second 1.5 to 2.8.
    product = var_all["target_over_mean_rv"] * var_all["mean_inverse_times_mean"]
    assert (product / var_all["weight_mean"] - 1).abs().max() < 0.02
    assert var_all["target_over_mean_rv"].min() == pytest.approx(0.74, abs=0.005)
    assert var_all["target_over_mean_rv"].max() == pytest.approx(1.17, abs=0.005)
    assert var_all["mean_inverse_times_mean"].min() == pytest.approx(1.53, abs=0.005)
    assert var_all["mean_inverse_times_mean"].max() == pytest.approx(2.80, abs=0.005)
    # Monthly variance over mean realized variance: 1.22 to 2.02 up to 2015-04, 0.67 to 1.21 after.
    assert var_all["variance_ratio_before"].min() == pytest.approx(1.22, abs=0.005)
    assert var_all["variance_ratio_before"].max() == pytest.approx(2.02, abs=0.005)
    assert var_all["variance_ratio_after"].min() == pytest.approx(0.67, abs=0.005)
    assert var_all["variance_ratio_after"].max() == pytest.approx(1.21, abs=0.005)
    # The volatility target lands nearer: 0.90 to 1.39 from all earlier months, 1.00 to 1.41 from 240,
    # and its largest weight is 2.4 to 3.6 (4.4 with the window).
    assert vol_all["sd_ratio"].min() == pytest.approx(0.90, abs=0.005)
    assert vol_all["sd_ratio"].max() == pytest.approx(1.39, abs=0.005)
    assert vol_240["sd_ratio"].min() == pytest.approx(1.00, abs=0.005)
    assert vol_240["sd_ratio"].max() == pytest.approx(1.41, abs=0.005)
    assert vol_all["weight_max"].min() == pytest.approx(2.39, abs=0.005)
    assert vol_all["weight_max"].max() == pytest.approx(3.64, abs=0.005)
    assert vol_240["weight_max"].max() == pytest.approx(4.41, abs=0.005)
    assert ((vol_all["sd_ratio"] - 1).abs() < (var_all["sd_ratio"] - 1).abs()).all()
    # The evidence does not change: same signs as with c fixed, no t statistic reaches 2.
    assert (table["alpha_t"].abs() < 1.96).all()
    assert table["alpha_t"].abs().max() == pytest.approx(1.61, abs=0.005)
    for part in (var_all, var_240, vol_all, vol_240):
        assert (np.sign(part["alpha"]) == np.sign(fixed["alpha"])).all()
    # The variance target from all earlier months is close to a change of scale of the fixed c rule.
    assert (var_all["alpha_t"] - fixed["alpha_t"]).abs().max() < 0.07
    assert (var_all["appraisal"] - fixed["appraisal"]).abs().max() < 0.02
    # The volatility target is a different signal: value's t goes from -1.58 to -1.28, momentum's from 1.07 to 1.28.
    assert fixed.loc["HML", "alpha_t"] == pytest.approx(-1.58, abs=0.005)
    assert vol_all.loc["HML", "alpha_t"] == pytest.approx(-1.28, abs=0.005)
    assert fixed.loc["Mom", "alpha_t"] == pytest.approx(1.07, abs=0.005)
    assert vol_all.loc["Mom", "alpha_t"] == pytest.approx(1.28, abs=0.005)
    assert (vol_all["alpha_t"] - fixed["alpha_t"]).abs().max() == pytest.approx(0.30, abs=0.005)
    # The managed market factor has the lower Sharpe ratio under every rule: 0.54 to 0.72 against 0.76.
    market = table.xs("Mkt-RF", level="factor")
    assert (market["sharpe_managed"] < market["sharpe_original"]).all()
    assert market["sharpe_managed"].min() == pytest.approx(0.54, abs=0.005)
    assert market["sharpe_managed"].max() == pytest.approx(0.72, abs=0.005)
    # The market, size and momentum factors were less volatile after 2015 than their target; the other three were not.
    calmer = vol_all["sd_original"] < vol_all["target_sd_first"]
    assert sorted(calmer[calmer].index) == ["Mkt-RF", "Mom", "SMB"]
    assert vol_all.loc["Mkt-RF", "sd_original"] == pytest.approx(4.48, abs=0.005)
    assert vol_all.loc["Mkt-RF", "target_sd_first"] == pytest.approx(5.40, abs=0.005)
    assert (vol_all["sd_ratio"] > 1).sum() == 5 and vol_all.loc["RMW", "sd_ratio"] < 1
    # The market alpha interval under the variance target is -21.3 to 28.9.
    assert var_all.loc["Mkt-RF", "alpha_low"] == pytest.approx(-21.32, abs=0.01)
    assert var_all.loc["Mkt-RF", "alpha_high"] == pytest.approx(28.91, abs=0.01)


def test_committed_target_table_is_what_the_code_produces(table, tmp_path):
    fresh = tmp_path / "table4_target.csv"
    table.to_csv(fresh, float_format="%.4f")
    committed = pd.read_csv(ROOT / "output" / "table4_target.csv", index_col=["factor", "rule"])
    pd.testing.assert_frame_equal(pd.read_csv(fresh, index_col=["factor", "rule"]), committed, rtol=1e-6)
    assert (ROOT / "output" / "table4_target.md").read_text() == run.target_to_markdown(table)
