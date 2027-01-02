"""A cap on the weight: worked by hand, its limiting cases, and the committed table says what the README says."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import run
from test_managed import month_ends
from test_reset import random_factor
from volman.cap import apply_cap, binding_share
from volman.managed import alpha_regression, managed_returns, sharpe_ratio
from volman.paper import FACTORS
from volman.target import managed_returns_target

ROOT = Path(__file__).resolve().parents[1]


def by_hand():
    idx = month_ends("2001-01-31", 4)
    return pd.DataFrame({"f": [2.0, -4.0, 6.0, 1.0], "weight": [0.5, 1.5, 3.0, 1.0]}, index=idx)


def test_cap_by_hand():
    series = by_hand()
    out = apply_cap(series, 1.0)
    # Weights 0.5, 1.5, 3, 1 become 0.5, 1, 1, 1. The last month sits on the cap and is not counted as binding.
    assert out["weight"].tolist() == [0.5, 1.0, 1.0, 1.0]
    assert out["managed"].tolist() == [1.0, -4.0, 6.0, 1.0]
    assert out["binds"].tolist() == [False, True, True, False]
    assert binding_share(out) == 0.5
    out = apply_cap(series, 2.0)
    assert out["weight"].tolist() == [0.5, 1.5, 2.0, 1.0]
    assert out["managed"].tolist() == [1.0, -6.0, 12.0, 1.0]
    assert binding_share(out) == 0.25
    # The input is left as it was.
    assert series["weight"].tolist() == [0.5, 1.5, 3.0, 1.0]


def test_no_cap_and_a_cap_above_every_weight_change_nothing():
    f, rv = random_factor(11)
    series = managed_returns(f, rv)
    for cap in (None, float(series["weight"].max()), 1e9):
        out = apply_cap(series, cap)
        pd.testing.assert_series_equal(out["weight"], series["weight"])
        np.testing.assert_allclose(out["managed"], series["managed"])
        assert binding_share(out) == 0.0


def test_a_cap_below_every_weight_gives_the_factor_itself():
    # If the cap binds in every month the position is constant, so the managed factor is the
    # original times the cap: same Sharpe ratio, no alpha, and a regression slope equal to the cap.
    f, rv = random_factor(12)
    series = managed_returns(f, rv)
    cap = float(series["weight"].min()) / 2
    out = apply_cap(series, cap)
    assert binding_share(out) == 1.0
    np.testing.assert_allclose(out["managed"], cap * series["f"])
    assert sharpe_ratio(out["managed"]) == pytest.approx(sharpe_ratio(out["f"]))
    fit = alpha_regression(out["managed"], out["f"])
    assert fit["alpha"] == pytest.approx(0.0, abs=1e-9)
    assert fit["beta"] == pytest.approx(cap)


def test_a_higher_cap_binds_in_no_more_months_and_only_binding_months_change():
    f, rv = random_factor(13)
    series = managed_returns(f, rv)
    caps = np.quantile(series["weight"], [0.2, 0.5, 0.8, 0.95])
    shares = []
    for cap in caps:
        out = apply_cap(series, float(cap))
        shares.append(binding_share(out))
        free = ~out["binds"]
        np.testing.assert_allclose(out.loc[free, "managed"], series.loc[free, "managed"])
        assert (out.loc[out["binds"], "weight"] == cap).all()
    assert shares == sorted(shares, reverse=True)
    assert shares == pytest.approx([0.8, 0.5, 0.2, 0.05], abs=0.01)


@pytest.mark.parametrize("power", [1.0, 0.5])
def test_same_as_the_cap_inside_managed_returns_target(power):
    f, rv = random_factor(14)
    free = managed_returns_target(f, rv, start="2001-01-01", power=power)
    cap = float(free["weight"].median())
    inside = managed_returns_target(f, rv, start="2001-01-01", power=power, cap=cap)
    outside = apply_cap(free, cap)
    np.testing.assert_allclose(outside["weight"], inside["weight"])
    np.testing.assert_allclose(outside["managed"], inside["managed"])


def test_a_cap_uses_nothing_from_later_months():
    f, rv = random_factor(15)
    before = apply_cap(managed_returns(f, rv, c=20.0), 1.5)
    f2, rv2 = f.copy(), rv.copy()
    f2.loc["2002-01-01":] = f2.loc["2002-01-01":] * 3 + 1
    rv2.loc["2002-01-01":] *= 5
    after = apply_cap(managed_returns(f2, rv2, c=20.0), 1.5)
    pd.testing.assert_frame_equal(before.loc[:"2001-12-31"], after.loc[:"2001-12-31"])
    assert after.loc["2002-01", "weight"].iloc[0] == before.loc["2002-01", "weight"].iloc[0]


def test_bad_arguments():
    series = by_hand()
    for cap in (0.0, -1.0):
        with pytest.raises(ValueError):
            apply_cap(series, cap)
    short = series.copy()
    short.loc[short.index[0], "weight"] = -0.5
    with pytest.raises(ValueError):
        apply_cap(short, 1.0)


@pytest.fixture(scope="module")
def table():
    monthly, daily = run.load()
    return run.cap_table(monthly, daily)


def part(table, rule, cap):
    return table.xs((rule, cap), level=("rule", "cap")).loc[list(FACTORS)]


def test_statements_in_the_readme(table):
    assert (table["n"] == 138).all()
    long_short = [f for f in FACTORS if f != "Mkt-RF"]
    fixed = {cap: part(table, "fixed", cap) for cap in ("none", "1", "1.5", "5")}
    vol = {cap: part(table, "volatility_all", cap) for cap in ("none", "1", "1.5", "5")}
    # A cap of 5 never binds after 2015 under either rule: the largest weights are 4.27 and 3.64.
    assert (fixed["5"]["bind_months"] == 0).all() and (vol["5"]["bind_months"] == 0).all()
    assert fixed["none"]["weight_max"].max() == pytest.approx(4.27, abs=0.005)
    assert vol["none"]["weight_max"].max() == pytest.approx(3.64, abs=0.005)
    for rule in (fixed, vol):
        pd.testing.assert_frame_equal(rule["5"].drop(columns=["bind_share_in"]), rule["none"].drop(columns=["bind_share_in"]))
    # Up to 2015-04 with c fixed it would have bound in 1 to 5 percent of the months.
    assert fixed["5"]["bind_share_in"].min() == pytest.approx(0.010, abs=0.0005)
    assert fixed["5"]["bind_share_in"].max() == pytest.approx(0.052, abs=0.0005)
    # With c fixed, a cap of 1 bound in 38 to 55 percent of the months up to 2015-04 and a cap of 1.5 in 25 to 35.
    assert fixed["1"]["bind_share_in"].min() == pytest.approx(0.38, abs=0.005)
    assert fixed["1"]["bind_share_in"].max() == pytest.approx(0.55, abs=0.005)
    assert fixed["1.5"]["bind_share_in"].min() == pytest.approx(0.25, abs=0.005)
    assert fixed["1.5"]["bind_share_in"].max() == pytest.approx(0.35, abs=0.005)
    # After 2015: 2 to 11 percent and 0 to 2 percent for the five long and short factors, 34 and 19 for the market.
    assert fixed["1"].loc[long_short, "bind_share"].min() == pytest.approx(0.02, abs=0.005)
    assert fixed["1"].loc[long_short, "bind_share"].max() == pytest.approx(0.11, abs=0.005)
    assert fixed["1.5"].loc[long_short, "bind_share"].min() == 0.0
    assert fixed["1.5"].loc[long_short, "bind_share"].max() == pytest.approx(0.02, abs=0.005)
    assert fixed["1.5"].loc[long_short, "bind_months"].max() == 3
    assert fixed["1"].loc["Mkt-RF", "bind_months"] == 47 and fixed["1.5"].loc["Mkt-RF", "bind_months"] == 26
    # So the caps barely change the five long and short factors under fixed c: risk against the
    # factor moves by at most 0.07 and the Sharpe ratio by at most 0.06.
    for cap in ("1", "1.5"):
        assert (fixed[cap].loc[long_short, "sd_ratio"] - fixed["none"].loc[long_short, "sd_ratio"]).abs().max() < 0.07
        assert (fixed[cap].loc[long_short, "sharpe_managed"] - fixed["none"].loc[long_short, "sharpe_managed"]).abs().max() < 0.06
    # The volatility target is above 1 in 53 to 74 percent of the months and above 1.5 in 21 to 49.
    assert vol["1"]["bind_share"].min() == pytest.approx(0.53, abs=0.005)
    assert vol["1"]["bind_share"].max() == pytest.approx(0.74, abs=0.005)
    assert vol["1.5"]["bind_share"].min() == pytest.approx(0.21, abs=0.005)
    assert vol["1.5"]["bind_share"].max() == pytest.approx(0.49, abs=0.005)
    # Its risk against the factor: 0.90 to 1.39 with no cap, 0.78 to 0.95 with a cap of 1, 0.87 to 1.22 with 1.5.
    assert vol["none"]["sd_ratio"].min() == pytest.approx(0.90, abs=0.005)
    assert vol["none"]["sd_ratio"].max() == pytest.approx(1.39, abs=0.005)
    assert vol["1"]["sd_ratio"].min() == pytest.approx(0.78, abs=0.005)
    assert vol["1"]["sd_ratio"].max() == pytest.approx(0.95, abs=0.005)
    assert vol["1.5"]["sd_ratio"].min() == pytest.approx(0.87, abs=0.005)
    assert vol["1.5"]["sd_ratio"].max() == pytest.approx(1.22, abs=0.005)
    # With a cap of 1.5 it is nearer to one than with no cap for five of the six; profitability is the exception.
    nearer = (vol["1.5"]["sd_ratio"] - 1).abs() < (vol["none"]["sd_ratio"] - 1).abs()
    assert nearer.sum() == 5 and not nearer["RMW"]
    # Managing helped the Sharpe ratio of momentum and profitability only.
    helped = vol["none"]["sharpe_managed"] > vol["none"]["sharpe_original"]
    assert sorted(helped[helped].index) == ["Mom", "RMW"]
    # With a cap of 1 the volatility target is mostly the factor itself, and its Sharpe ratio
    # moves toward the factor's for all six.
    free_gap = (vol["none"]["sharpe_managed"] - vol["none"]["sharpe_original"]).abs()
    capped_gap = (vol["1"]["sharpe_managed"] - vol["1"]["sharpe_original"]).abs()
    assert (capped_gap < free_gap).all()
    assert vol["1"]["beta"].min() == pytest.approx(0.74, abs=0.005)
    assert vol["1"]["beta"].max() == pytest.approx(0.94, abs=0.005)
    assert vol["none"].loc["Mom", "sharpe_managed"] == pytest.approx(0.34, abs=0.005)
    assert vol["1"].loc["Mom", "sharpe_managed"] == pytest.approx(0.26, abs=0.005)
    assert vol["none"].loc["RMW", "sharpe_managed"] == pytest.approx(0.29, abs=0.005)
    assert vol["1"].loc["RMW", "sharpe_managed"] == pytest.approx(0.23, abs=0.005)
    # The market: capping raises the managed Sharpe ratio under both rules. 0.54 to 0.71 and 0.65
    # with c fixed, 0.71 to 0.74 and 0.76 with the volatility target, against 0.76 for the market.
    market = table.xs("Mkt-RF", level="factor")
    assert market.loc[("fixed", "none"), "sharpe_managed"] == pytest.approx(0.54, abs=0.005)
    assert market.loc[("fixed", "1"), "sharpe_managed"] == pytest.approx(0.71, abs=0.005)
    assert market.loc[("fixed", "1.5"), "sharpe_managed"] == pytest.approx(0.65, abs=0.005)
    assert market.loc[("volatility_all", "none"), "sharpe_managed"] == pytest.approx(0.71, abs=0.005)
    assert market.loc[("volatility_all", "1"), "sharpe_managed"] == pytest.approx(0.74, abs=0.005)
    assert market.loc[("volatility_all", "1.5"), "sharpe_managed"] == pytest.approx(0.76, abs=0.005)
    assert market["sharpe_original"].iloc[0] == pytest.approx(0.76, abs=0.005)
    # Only the volatility target capped at 1.5 is not below the market, and it is level with it to within 0.001.
    gap = market["sharpe_managed"] - market["sharpe_original"]
    assert (gap.drop(("volatility_all", "1.5")) < 0).all()
    assert abs(gap.loc[("volatility_all", "1.5")]) < 0.001
    # In the 47 months in which the fixed c weight on the market was above 1, the market returned
    # 0.37 percent a month on average against 1.31 in the other 91, and those 47 months hold 83
    # percent of the sum of squares of the uncapped managed return.
    monthly, daily = run.load()
    rv = run.realized_variance(daily["Mkt-RF"])
    c = managed_returns(monthly["Mkt-RF"], rv, end=run.END).attrs["c"]
    free = managed_returns(monthly["Mkt-RF"], rv, start=pd.Timestamp(run.END) + pd.Timedelta(days=1), c=c)
    binds = apply_cap(free, 1.0)["binds"]
    assert binds.sum() == 47
    assert free.loc[binds, "f"].mean() == pytest.approx(0.37, abs=0.005)
    assert free.loc[~binds, "f"].mean() == pytest.approx(1.31, abs=0.005)
    assert (free.loc[binds, "managed"] ** 2).sum() / (free["managed"] ** 2).sum() == pytest.approx(0.83, abs=0.005)
    # No t statistic reaches 2. The largest in size is 1.68, momentum under the volatility target
    # capped at 1.5, up from 1.28 with no cap; its interval is -0.41 to 5.48.
    assert (table["alpha_t"].abs() < 1.96).all()
    assert table["alpha_t"].abs().idxmax() == ("Mom", "volatility_all", "1.5")
    assert table["alpha_t"].abs().max() == pytest.approx(1.68, abs=0.005)
    assert vol["none"].loc["Mom", "alpha_t"] == pytest.approx(1.28, abs=0.005)
    assert vol["1.5"].loc["Mom", "alpha_low"] == pytest.approx(-0.41, abs=0.01)
    assert vol["1.5"].loc["Mom", "alpha_high"] == pytest.approx(5.48, abs=0.01)
    # Every alpha keeps the sign it has with no cap.
    for rule in (fixed, vol):
        for cap in ("1", "1.5"):
            assert (np.sign(rule[cap]["alpha"]) == np.sign(rule["none"]["alpha"])).all()


def test_committed_cap_table_is_what_the_code_produces(table, tmp_path):
    fresh = tmp_path / "table5_cap.csv"
    table.to_csv(fresh, float_format="%.4f")
    index, kinds = ["factor", "rule", "cap"], {"cap": str}
    committed = pd.read_csv(ROOT / "output" / "table5_cap.csv", index_col=index, dtype=kinds)
    pd.testing.assert_frame_equal(pd.read_csv(fresh, index_col=index, dtype=kinds), committed, rtol=1e-6)
    assert (ROOT / "output" / "table5_cap.md").read_text() == run.cap_to_markdown(table)
