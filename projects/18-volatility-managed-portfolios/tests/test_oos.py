"""Out of sample split: c is carried from the earlier months, and the summary numbers are right."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import run
from test_managed import month_ends, simulate
from volman.managed import alpha_regression, managed_returns, realized_variance
from volman.oos import appraisal_ratio, expected_t, gap_in_standard_errors, split_sample
from volman.paper import FACTORS

ROOT = Path(__file__).resolve().parents[1]


def test_given_c_is_used_as_it_is():
    # Realized variance 1, 4, 2, 1 and factor returns 9, 2, 8, 6, as in test_managed.
    # With c = 2 the weights in months 2 to 4 are 2/1, 2/4, 2/2 and the managed
    # returns 4, 4, 6. Their standard deviation is not the factor's.
    idx = month_ends("2001-01-31", 4)
    out = managed_returns(pd.Series([9.0, 2.0, 8.0, 6.0], index=idx), pd.Series([1.0, 4.0, 2.0, 1.0], index=idx), c=2.0)
    assert out.attrs["c"] == 2.0
    assert out["weight"].tolist() == pytest.approx([2.0, 0.5, 1.0])
    assert out["managed"].tolist() == pytest.approx([4.0, 4.0, 6.0])
    assert out["managed"].std() != pytest.approx(out["f"].std())


def test_c_must_be_positive():
    idx = month_ends("2001-01-31", 3)
    f, rv = pd.Series([1.0, 2.0, 3.0], index=idx), pd.Series([1.0, 1.0, 1.0], index=idx)
    for bad in (0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            managed_returns(f, rv, c=bad)


def test_appraisal_ratio_by_hand():
    # Monthly alpha 0.5 percent and monthly residual standard deviation 2 percent.
    # A year: alpha 6, residual standard deviation 2 * sqrt(12), ratio 3 / sqrt(12) = 0.866.
    # alpha_regression multiplies returns by 12, so it reports alpha 6 and RMSE 24.
    assert appraisal_ratio({"alpha": 6.0, "rmse": 24.0}) == pytest.approx(3.0 / np.sqrt(12.0))
    # The ratio does not change when the managed return is scaled, which is what c does.
    idx = month_ends("2001-01-31", 4)
    f = pd.Series([1.0, 2.0, 3.0, 4.0], index=idx)
    y = pd.Series([3.0, 5.0, 8.0, 8.0], index=idx)
    one = appraisal_ratio(alpha_regression(y, f))
    assert one == pytest.approx(1.5 * np.sqrt(12.0) / np.sqrt(0.9))
    assert appraisal_ratio(alpha_regression(0.2 * y, f)) == pytest.approx(one)


def test_expected_t_and_gap_by_hand():
    # A t of 4 from 400 months is 0.2 a month to the half power; 100 months give 2.
    assert expected_t(4.0, 400, 100) == pytest.approx(2.0)
    # Observed 0 against expected 2, with variance 1 + 100 / 400.
    assert gap_in_standard_errors(4.0, 400, 0.0, 100) == pytest.approx(-2.0 / np.sqrt(1.25))
    assert gap_in_standard_errors(4.0, 400, 2.0, 100) == pytest.approx(0.0)
    with pytest.raises(ValueError):
        expected_t(1.0, 0, 10)


def test_split_uses_nothing_from_after_the_cut_to_set_c():
    rng = np.random.default_rng(11)
    idx = month_ends("1990-01-31", 120)
    f = pd.Series(rng.normal(0.5, 4.0, 120), index=idx)
    rv = pd.Series(rng.uniform(5.0, 30.0, 120), index=idx)
    cut = idx[79]
    base = split_sample(f, rv, cut)
    assert base["in"]["n"] == 79 and base["out"]["n"] == 40  # the first month has no lagged variance
    assert base["in"]["last_month"] == cut.strftime("%Y-%m")
    assert base["out"]["first_month"] == idx[80].strftime("%Y-%m")
    # c is the one a run that stops at the cut would have set.
    assert base["c"] == pytest.approx(managed_returns(f, rv, end=cut).attrs["c"])
    # Changing every return and variance after the cut leaves c and the in sample part alone.
    f2, rv2 = f.copy(), rv.copy()
    f2.iloc[80:] *= 3.0
    rv2.iloc[80:] *= 5.0
    changed = split_sample(f2, rv2, cut)
    assert changed["c"] == base["c"]
    assert changed["in"] == base["in"]
    assert changed["out"]["alpha"] != pytest.approx(base["out"]["alpha"])
    # The out of sample managed return is c over last month's variance times the return.
    by_hand = (base["c"] / rv.shift(1) * f).iloc[80:]
    fit = alpha_regression(by_hand, f.iloc[80:])
    assert base["out"]["alpha"] == pytest.approx(fit["alpha"])
    assert base["out"]["alpha_low"] == pytest.approx(fit["alpha"] - 1.96 * fit["alpha_se"])


def test_split_needs_months_after_the_cut():
    idx = month_ends("2001-01-31", 12)
    f = pd.Series(np.arange(12.0), index=idx)
    rv = pd.Series(np.linspace(1.0, 2.0, 12), index=idx)
    with pytest.raises(ValueError):
        split_sample(f, rv, idx[-1])


def test_gap_is_centred_with_unit_spread_when_the_effect_continues():
    # Persistent volatility and a constant mean return through the whole sample, so
    # the effect after the cut is the effect before it. The gap should then average
    # about zero with a standard deviation of about one, which is what reading it
    # against 2 assumes.
    gaps = []
    for seed in range(120):
        monthly, daily = simulate(5000 + seed, 720, persistent_vol=True)
        gaps.append(split_sample(monthly, realized_variance(daily), monthly.index[575])["gap"])
    gaps = np.array(gaps)
    assert abs(gaps.mean()) < 0.35
    assert 0.75 < gaps.std(ddof=1) < 1.35


@pytest.fixture(scope="module")
def table():
    monthly, daily = run.load()
    return run.out_of_sample_table(monthly, daily)


def test_out_of_sample_months(table):
    for factor in FACTORS:
        assert table.loc[factor, "first_month"] == "2015-05"
        assert table.loc[factor, "last_month"] == "2026-10"
        assert table.loc[factor, "n"] == 138


def test_in_sample_columns_are_the_replication_table(table):
    monthly, daily = run.load()
    rep = run.replication_table(monthly, daily)
    for factor in FACTORS:
        assert table.loc[factor, "alpha_in"] == pytest.approx(rep.loc[factor, "alpha"])
        assert table.loc[factor, "n_in"] == rep.loc[factor, "n"]
        assert table.loc[factor, "sharpe_managed_in"] == pytest.approx(rep.loc[factor, "sharpe_managed"])


def test_statements_in_the_readme(table):
    # No out of sample alpha is more than two standard errors from zero.
    assert (table["alpha_t"].abs() < 1.96).all()
    # Every factor did worse than its in sample effect implies, HML by about two standard errors.
    assert (table["gap"] < 0).all()
    assert table["gap"].idxmin() == "HML" and -2.2 < table.loc["HML", "gap"] < -1.9
    # The managed market factor had the lower Sharpe ratio; managed momentum and profitability the higher.
    assert table.loc["Mkt-RF", "sharpe_managed"] < table.loc["Mkt-RF", "sharpe_original"]
    for factor in ("Mom", "RMW"):
        assert table.loc[factor, "sharpe_managed"] > table.loc[factor, "sharpe_original"]
    # With c fixed the five long and short factors ran at about half the factor's risk or less.
    ratio = table["sd_managed"] / table["sd_original"]
    assert ratio["Mkt-RF"] == pytest.approx(0.98, abs=0.01)
    assert (ratio.drop("Mkt-RF") < 0.52).all()
    # The median weight is c over the median lagged variance, so the ratio of the median
    # weights is the ratio of the median variances: 2.3 to 4.0 times, 1.3 for the market.
    rv_ratio = table["weight_median_in"] / table["weight_median"]
    assert rv_ratio["Mkt-RF"] == pytest.approx(1.32, abs=0.01)
    assert rv_ratio.drop("Mkt-RF").min() == pytest.approx(2.27, abs=0.01)
    assert rv_ratio.drop("Mkt-RF").max() == pytest.approx(3.97, abs=0.01)


def test_committed_out_of_sample_table_is_what_the_code_produces(table, tmp_path):
    fresh = tmp_path / "table2_out_of_sample.csv"
    table.to_csv(fresh, float_format="%.4f")
    committed = pd.read_csv(ROOT / "output" / "table2_out_of_sample.csv", index_col="factor")
    pd.testing.assert_frame_equal(pd.read_csv(fresh, index_col="factor"), committed, rtol=1e-6)
    assert (ROOT / "output" / "table2_out_of_sample.md").read_text() == run.oos_to_markdown(table)
