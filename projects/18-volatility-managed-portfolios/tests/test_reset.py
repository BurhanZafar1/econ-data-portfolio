"""Resetting c each January: only earlier months are used, and the committed table says what the README says."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import run
from test_managed import month_ends
from volman.managed import alpha_regression, managed_returns
from volman.oos import appraisal_ratio, managed_returns_reset, reset_sample, yearly_c
from volman.paper import FACTORS

ROOT = Path(__file__).resolve().parents[1]


def random_factor(seed, start="1990-01-31", periods=180):
    rng = np.random.default_rng(seed)
    idx = month_ends(start, periods)
    return pd.Series(rng.normal(0.5, 4.0, periods), index=idx), pd.Series(rng.uniform(5.0, 30.0, periods), index=idx)


def test_yearly_c_by_hand():
    # Months 2001-09 to 2002-02. Realized variance 1, 4, 2, 1, 1, 1 and factor returns 9, 2, 8, 6, 5, 7.
    # The months of 2001 that have a lagged variance are October to December: returns 2, 8, 6
    # over variances 1, 4, 2, which is 2, 2, 3. As in test_managed, c = sqrt(28).
    idx = month_ends("2001-09-30", 6)
    f = pd.Series([9.0, 2.0, 8.0, 6.0, 5.0, 7.0], index=idx)
    rv = pd.Series([1.0, 4.0, 2.0, 1.0, 1.0, 1.0], index=idx)
    c = np.sqrt(28.0)
    assert yearly_c(f, rv, [2002], min_months=3).loc[2002] == pytest.approx(c)
    # January and February 2002 follow months with variance 1, so the weight is c and the managed return c times 5 and 7.
    out = managed_returns_reset(f, rv, start="2002-01-01", min_months=3)
    assert list(out.index) == list(idx[4:])
    assert out["c"].tolist() == pytest.approx([c, c])
    assert out["weight"].tolist() == pytest.approx([c, c])
    assert out["managed"].tolist() == pytest.approx([5 * c, 7 * c])


def test_constant_variance_gives_c_equal_to_the_variance():
    # With the same variance v every month the managed return is c * f / v, so c = v in every year.
    f, _ = random_factor(1)
    rv = pd.Series(4.0, index=f.index)
    assert yearly_c(f, rv, range(2001, 2005)).tolist() == pytest.approx([4.0] * 4)
    out = managed_returns_reset(f, rv, start="2001-01-01")
    np.testing.assert_allclose(out["managed"], out["f"])


def test_c_for_a_year_is_what_a_run_ending_last_december_would_set():
    f, rv = random_factor(2)
    c = yearly_c(f, rv, [2001, 2003])
    assert c.loc[2001] == pytest.approx(managed_returns(f, rv, end="2000-12-31").attrs["c"])
    assert c.loc[2003] == pytest.approx(managed_returns(f, rv, end="2002-12-31").attrs["c"])
    # With a window, only the last 120 months before January count.
    w = yearly_c(f, rv, [2003], window=120)
    assert w.loc[2003] == pytest.approx(managed_returns(f, rv, start="1993-01-01", end="2002-12-31").attrs["c"])
    assert w.loc[2003] != pytest.approx(c.loc[2003])


def test_reset_uses_nothing_from_the_year_itself_or_later():
    f, rv = random_factor(3)
    base = managed_returns_reset(f, rv, start="2001-01-01")
    f2, rv2 = f.copy(), rv.copy()
    f2.loc["2003-01-01":] *= 3.0
    rv2.loc["2003-01-01":] *= 5.0
    changed = managed_returns_reset(f2, rv2, start="2001-01-01")
    # Everything up to the end of 2002 is unchanged, and so is the constant in force during 2003.
    pd.testing.assert_frame_equal(base.loc[:"2002-12-31"], changed.loc[:"2002-12-31"])
    assert changed.loc["2003", "c"].tolist() == pytest.approx(base.loc["2003", "c"].tolist())
    # From 2004 the constant has seen the changed year and differs.
    assert changed.loc["2004-06-30", "c"] != pytest.approx(base.loc["2004-06-30", "c"])
    # The same holds with a trailing window.
    a = managed_returns_reset(f, rv, start="2001-01-01", window=120)
    b = managed_returns_reset(f2, rv2, start="2001-01-01", window=120)
    pd.testing.assert_frame_equal(a.loc[:"2003-01-31", ["c"]], b.loc[:"2003-01-31", ["c"]])


def test_c_is_one_number_within_a_year_and_the_weight_is_c_over_last_months_variance():
    f, rv = random_factor(4)
    out = managed_returns_reset(f, rv, start="2001-05-01", end="2004-10-31")
    assert out.index[0] == pd.Timestamp("2001-05-31") and out.index[-1] == pd.Timestamp("2004-10-31")
    assert (out.groupby(out.index.year)["c"].nunique() == 1).all()
    assert out["c"].nunique() == 4
    np.testing.assert_allclose(out["weight"] * rv.shift(1).loc[out.index], out["c"])
    np.testing.assert_allclose(out["managed"], out["weight"] * out["f"])


def test_short_history_and_short_window_are_refused():
    f, rv = random_factor(5)
    with pytest.raises(ValueError):
        yearly_c(f, rv, [1995])  # 59 usable months before 1995
    with pytest.raises(ValueError):
        yearly_c(f, rv, [2003], window=60)
    with pytest.raises(ValueError):
        managed_returns_reset(f, rv, start="2030-01-01")


def test_reset_sample_shares_the_fixed_rule_and_the_in_sample_part():
    f, rv = random_factor(6)
    cut = pd.Timestamp("2001-04-30")
    res = reset_sample(f, rv, cut)
    assert res["c_fixed"] == pytest.approx(managed_returns(f, rv, end=cut).attrs["c"])
    assert res["c_first"] == pytest.approx(managed_returns(f, rv, end="2000-12-31").attrs["c"])
    assert res["c_last"] == pytest.approx(managed_returns(f, rv, end="2003-12-31").attrs["c"])
    assert res["fixed"]["n"] == res["reset"]["n"] == 44
    by_hand = managed_returns_reset(f, rv, start="2001-05-01")
    fit = alpha_regression(by_hand["managed"], by_hand["f"])
    assert res["reset"]["alpha"] == pytest.approx(fit["alpha"])
    assert res["reset"]["appraisal"] == pytest.approx(appraisal_ratio(fit))


def test_when_volatility_steps_up_only_the_window_brings_the_risk_back():
    # 480 months. The factor's variance is four times as large in the last 240, and each
    # month's realized variance is the true one with noise. A constant set on the whole
    # past keeps counting the calm first half, so the managed factor runs under the
    # factor's risk; a constant set on the last 120 months has forgotten it by the last 120.
    ratios = {"all": [], "window": []}
    for seed in range(40):
        rng = np.random.default_rng(900 + seed)
        idx = month_ends("1980-01-31", 480)
        true_var = np.where(np.arange(480) < 240, 9.0, 36.0)
        f = pd.Series(rng.normal(0.4, np.sqrt(true_var)), index=idx)
        rv = pd.Series(true_var * rng.chisquare(21, 480) / 21, index=idx)
        for name, window in (("all", None), ("window", 120)):
            out = managed_returns_reset(f, rv, start="2010-01-01", window=window)
            ratios[name].append(out["managed"].std(ddof=1) / out["f"].std(ddof=1))
    assert np.mean(ratios["all"]) < 0.75
    assert 0.85 < np.mean(ratios["window"]) < 1.15


@pytest.fixture(scope="module")
def table():
    monthly, daily = run.load()
    return run.reset_table(monthly, daily)


def test_fixed_rows_are_the_out_of_sample_table(table):
    monthly, daily = run.load()
    oos = run.out_of_sample_table(monthly, daily)
    for factor in FACTORS:
        row = table.loc[(factor, "fixed")]
        assert row["n"] == 138
        assert row["alpha"] == pytest.approx(oos.loc[factor, "alpha"])
        assert row["c_first"] == row["c_last"] == pytest.approx(oos.loc[factor, "c"])


def test_statements_in_the_readme(table):
    fixed, expanding, trailing = (table.xs(rule, level="rule") for rule in ("fixed", "expanding", "trailing_240"))
    # Resetting c from all earlier months moves it by at most 10 percent over the eleven
    # resets, and by under 0.1 percent for the market.
    growth = expanding["c_last"] / fixed["c_first"] - 1
    assert growth.abs().max() == pytest.approx(0.101, abs=0.002)
    assert growth.idxmax() == "CMA"
    assert abs(growth["Mkt-RF"]) < 0.001
    # So risk against the factor moves by at most 0.01, and the five long and short factors stay at 0.29 to 0.51.
    assert (expanding["sd_ratio"] - fixed["sd_ratio"]).abs().max() < 0.011
    assert expanding["sd_ratio"].drop("Mkt-RF").min() == pytest.approx(0.29, abs=0.005)
    assert expanding["sd_ratio"].drop("Mkt-RF").max() == pytest.approx(0.51, abs=0.005)
    # Alphas move by at most 0.06 of a point, t statistics by 0.04 and appraisal ratios by 0.02.
    assert (expanding["alpha"] - fixed["alpha"]).abs().max() < 0.06
    assert (expanding["alpha_t"] - fixed["alpha_t"]).abs().max() < 0.04
    assert (expanding["appraisal"] - fixed["appraisal"]).abs().max() < 0.02
    # The 240 month window: c in 2015 is 1.4 to 2.4 times the fixed one for five factors and lower for value.
    first = trailing["c_first"] / fixed["c_first"]
    assert first.drop("HML").min() == pytest.approx(1.41, abs=0.01)
    assert first.drop("HML").max() == pytest.approx(2.39, abs=0.01)
    assert first["HML"] == pytest.approx(0.94, abs=0.01)
    # Risk against the factor: market 1.49, size 1.14, momentum 0.86, investment 0.70, profitability 0.66, value 0.37.
    expected = {"Mkt-RF": 1.49, "SMB": 1.14, "Mom": 0.86, "CMA": 0.70, "RMW": 0.66, "HML": 0.37}
    for factor, value in expected.items():
        assert trailing.loc[factor, "sd_ratio"] == pytest.approx(value, abs=0.005)
    # The alphas in percent are larger in size where the positions are, but no t statistic
    # reaches 2 under any rule and none moves by more than 0.24.
    assert (table["alpha_t"].abs() < 1.96).all()
    assert (trailing["alpha_t"] - fixed["alpha_t"]).abs().max() < 0.24
    assert (trailing["appraisal"] - fixed["appraisal"]).abs().max() < 0.07
    assert trailing.loc["Mom", "alpha"] == pytest.approx(2.67, abs=0.005)
    assert trailing.loc["Mkt-RF", "alpha"] == pytest.approx(3.01, abs=0.005)
    # The sign of every alpha is the same under the three rules.
    assert (np.sign(expanding["alpha"]) == np.sign(fixed["alpha"])).all()
    assert (np.sign(trailing["alpha"]) == np.sign(fixed["alpha"])).all()
    # The window brings larger weights: the market's largest goes from 4.3 to 7.6.
    assert fixed.loc["Mkt-RF", "weight_max"] == pytest.approx(4.27, abs=0.01)
    assert trailing.loc["Mkt-RF", "weight_max"] == pytest.approx(7.59, abs=0.01)


def test_why_the_long_sample_constant_is_small():
    # The README says the standard deviation of return over lagged variance was 1.7 to 3.0 times
    # as large up to 2015-04 as after it for the five long and short factors (1.2 for the market),
    # and that 5 percent of the months hold about half of its sum of squares.
    monthly, daily = run.load()
    ratios, shares = {}, {}
    for factor in FACTORS:
        rv = run.realized_variance(daily[factor])
        before = managed_returns(monthly[factor], rv, end=run.END, c=1.0)["managed"]
        after = managed_returns(monthly[factor], rv, start="2015-05-01", c=1.0)["managed"]
        ratios[factor] = before.std(ddof=1) / after.std(ddof=1)
        squares = ((before - before.mean()) ** 2).sort_values(ascending=False)
        shares[factor] = squares.iloc[: round(0.05 * len(squares))].sum() / squares.sum()
    ratios, shares = pd.Series(ratios), pd.Series(shares)
    assert ratios["Mkt-RF"] == pytest.approx(1.23, abs=0.01)
    assert ratios.drop("Mkt-RF").min() == pytest.approx(1.70, abs=0.01)
    assert ratios.drop("Mkt-RF").max() == pytest.approx(3.03, abs=0.01)
    assert shares.min() == pytest.approx(0.47, abs=0.01) and shares.max() == pytest.approx(0.58, abs=0.01)


def test_statements_about_the_120_month_window(table):
    monthly, daily = run.load()
    res = {f: reset_sample(monthly[f], run.realized_variance(daily[f]), run.END, window=120) for f in FACTORS}
    ratio = pd.Series({f: r["reset"]["sd_managed"] / r["reset"]["sd_original"] for f, r in res.items()})
    fixed = table.xs("fixed", level="rule")["sd_ratio"]
    assert (ratio > fixed).all()
    assert ratio.min() == pytest.approx(0.44, abs=0.005) and ratio.max() == pytest.approx(1.36, abs=0.005)
    assert all(abs(r["reset"]["alpha_t"]) < 1.96 for r in res.values())
    assert res["RMW"]["fixed"]["alpha_t"] == pytest.approx(1.21, abs=0.005)
    assert res["RMW"]["reset"]["alpha_t"] == pytest.approx(0.44, abs=0.005)


def test_committed_reset_table_is_what_the_code_produces(table, tmp_path):
    fresh = tmp_path / "table3_reset_c.csv"
    table.to_csv(fresh, float_format="%.4f")
    committed = pd.read_csv(ROOT / "output" / "table3_reset_c.csv", index_col=["factor", "rule"])
    pd.testing.assert_frame_equal(pd.read_csv(fresh, index_col=["factor", "rule"]), committed, rtol=1e-6)
    assert (ROOT / "output" / "table3_reset_c.md").read_text() == run.reset_to_markdown(table)
