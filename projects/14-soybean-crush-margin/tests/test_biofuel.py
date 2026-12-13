import numpy as np
import pandas as pd
import pytest

from conftest import ROOT
from crush_margin.biofuel import (
    change_regression,
    changes,
    compare,
    detrend,
    lead_lag,
    load_biomass_diesel,
    parse_mer,
    per_day,
)


def mer_table():
    # The long layout of a Monthly Energy Review CSV table, with an annual row (month 13).
    rows = [
        ("BDPRMUS", 202011, "150.5", "Million Gallons"),
        ("BDPRMUS", 202012, "149.5", "Million Gallons"),
        ("BDPRMUS", 202013, "300", "Million Gallons"),
        ("BDPRMUS", 202101, "140", "Million Gallons"),
        ("BDPRPUS", 202011, "3583", "Thousand Barrels"),
        ("BDPRPUS", 202012, "3560", "Thousand Barrels"),
    ]
    return pd.DataFrame(rows, columns=["MSN", "YYYYMM", "Value", "Unit"])


def monthly(values, start="2015-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_parse_mer_drops_the_annual_row_and_keeps_months_in_order():
    series = parse_mer(mer_table(), "BDPRMUS")
    assert list(series.index) == list(pd.date_range("2020-11-01", periods=3, freq="MS"))
    assert series.tolist() == [150.5, 149.5, 140.0]
    assert series.name == "biodiesel"


def test_parse_mer_rejects_what_it_cannot_use():
    with pytest.raises(ValueError, match="not in the table"):
        parse_mer(mer_table(), "B1PRMUS")
    with pytest.raises(ValueError, match="expected Million Gallons"):
        parse_mer(mer_table(), "BDPRPUS")
    not_available = mer_table()
    not_available.loc[1, "Value"] = "Not Available"
    with pytest.raises(ValueError, match="not a number in 202012"):
        parse_mer(not_available, "BDPRMUS")
    with pytest.raises(ValueError, match="one row per calendar month"):
        parse_mer(mer_table().drop(index=1), "BDPRMUS")
    negative = mer_table()
    negative.loc[0, "Value"] = "-1"
    with pytest.raises(ValueError, match="negative"):
        parse_mer(negative, "BDPRMUS")


def test_per_day_uses_the_length_of_each_month():
    # 2024 is a leap year: 31, 29 and 31 days.
    out = per_day(monthly([310.0, 290.0, 310.0], start="2024-01-01"))
    assert out.tolist() == pytest.approx([10.0, 10.0, 10.0])
    assert per_day(monthly([280.0], start="2023-02-01")).iloc[0] == pytest.approx(10.0)


def test_detrend_removes_a_straight_line_exactly():
    t = np.arange(40.0)
    wave = np.sin(t)
    resid = detrend(monthly(3 + 0.5 * t))
    assert np.abs(resid).max() < 1e-9
    # The residual of line plus wave equals the residual of the wave alone.
    assert detrend(monthly(3 + 0.5 * t + wave)).tolist() == pytest.approx(detrend(monthly(wave)).tolist())


def test_changes_hand_calculation():
    share = monthly([30.0, 31.0, 35.0, 33.0])
    production = monthly([100.0, 100.0, 200.0, 50.0])
    d = changes(share, production, months=2)
    assert d["share_change_pp"].tolist() == pytest.approx([5.0, 2.0])
    assert d["production_change_pct"].tolist() == pytest.approx([100 * np.log(2), -100 * np.log(2)])


def test_compare_two_unrelated_trending_series():
    # Two series that share nothing except an upward line. In levels they look
    # closely related; detrended and in 12 month changes they do not.
    rng = np.random.default_rng(7)
    n = 240
    t = np.arange(n)
    share = monthly(30 + 0.05 * t + rng.normal(0, 1, n))
    production = monthly(np.exp(1 + 0.008 * t + rng.normal(0, 0.05, n)))
    out = compare(share, production)
    assert out["level_correlation"] > 0.8
    assert abs(out["detrended_correlation"]) < 0.15
    assert abs(out["change_correlation"]) < 0.15
    assert out["months"] == n and out["change_months"] == n - 12
    assert out["production_correlation_with_calendar"] > 0.9


def test_compare_finds_a_link_that_is_there():
    # The share moves with log production around no trend at all.
    rng = np.random.default_rng(11)
    n = 240
    log_q = np.cumsum(rng.normal(0, 0.03, n)) * 0.3 + rng.normal(0, 0.05, n)
    share = monthly(35 + 20 * log_q + rng.normal(0, 0.2, n))
    out = compare(share, monthly(np.exp(log_q)))
    assert out["change_correlation"] > 0.9


def test_compare_rejects_bad_input():
    a, b = monthly(np.arange(1.0, 31.0)), monthly(np.arange(1.0, 31.0))
    with pytest.raises(ValueError, match="one index"):
        compare(a, b.iloc[1:])
    with pytest.raises(ValueError, match="positive"):
        compare(a, b - 1)
    with pytest.raises(ValueError, match="too few"):
        compare(a.iloc[:14], b.iloc[:14])
    c = a.copy()
    c.iloc[3] = np.nan
    with pytest.raises(ValueError, match="missing"):
        compare(c, b)


def test_change_regression_recovers_a_known_slope():
    # share = 40 + 0.2 * (100 * log production), so a 1 percent change in production moves the share 0.2 points.
    rng = np.random.default_rng(3)
    log_q = np.cumsum(rng.normal(0, 0.04, 200))
    share = monthly(40 + 0.2 * 100 * log_q)
    out = change_regression(share, monthly(np.exp(log_q)))
    assert out["slope"] == pytest.approx(0.2, abs=1e-9)
    assert out["r_squared"] == pytest.approx(1.0)
    assert out["n"] == 188


def test_lead_lag_finds_the_month_shift():
    # The share copies log production of 3 months earlier.
    rng = np.random.default_rng(5)
    log_q = np.cumsum(rng.normal(0, 0.04, 200))
    production = monthly(np.exp(log_q))
    share = (40 + 10 * np.log(production)).shift(3).bfill()
    out = lead_lag(share, production, [-3, 0, 3])
    assert out[3] == pytest.approx(1.0)
    assert out[3] > out[0] > out[-3]


def test_committed_extract_matches_the_published_annual_totals():
    # Month 13 rows are the EIA's own annual totals; the monthly rows must add up to them.
    raw = pd.read_csv(ROOT / "data" / "raw" / "eia_biomass_diesel.csv")
    for msn in ("BDPRMUS", "B1PRMUS"):
        monthly_sum = parse_mer(raw, msn).groupby(lambda m: m.year).sum()
        rows = raw[(raw["MSN"] == msn) & (raw["YYYYMM"] % 100 == 13)]
        annual = pd.Series(rows["Value"].to_numpy(dtype=float), index=rows["YYYYMM"].to_numpy() // 100)
        assert len(annual) >= 15
        # Published values are rounded to 0.001 million gallons, so 12 months can be off by 0.006.
        assert (monthly_sum.reindex(annual.index) - annual).abs().max() < 0.01


def test_load_biomass_diesel_keeps_only_months_with_both_fuels():
    panel = load_biomass_diesel(ROOT / "data" / "raw")
    assert panel.index.min() == pd.Timestamp("2011-01-01")
    assert not panel.isna().any().any()
    assert (panel["biomass_diesel"] - panel["biodiesel"] - panel["renewable_diesel"]).abs().max() < 1e-9
    assert panel.index.equals(pd.date_range(panel.index.min(), panel.index.max(), freq="MS"))
