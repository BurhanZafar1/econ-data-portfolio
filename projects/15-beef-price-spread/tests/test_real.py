import numpy as np
import pandas as pd
import pytest

from beef_spread.real import deflate_spreads, deflator, fill_gaps, load_cpi, trend_per_year
from beef_spread.spread import SHARE_COLUMNS, add_spreads, summary_by_period


def monthly(values, start="2020-01"):
    return pd.Series(values, index=pd.period_range(start, periods=len(values), freq="M"), dtype=float)


def panel():
    index = pd.period_range("2020-01", periods=3, freq="M")
    return pd.DataFrame(
        {"retail": [400.0, 500.0, 800.0], "wholesale": [240.0, 300.0, 500.0], "net_farm": [200.0, 250.0, 400.0]},
        index=index,
    )


def test_deflator_hand_calculation():
    # Prices double between the first and last month, so one early cent is two late cents.
    factor = deflator(monthly([100.0, 125.0, 200.0]), pd.period_range("2020-01", periods=3, freq="M"), "2020-03")
    assert factor.tolist() == pytest.approx([2.0, 1.6, 1.0])


def test_deflator_rejects_a_month_without_cpi():
    months = pd.period_range("2020-01", periods=3, freq="M")
    cpi = monthly([100.0, np.nan, 104.0])
    with pytest.raises(ValueError, match="2020-02"):
        deflator(cpi, months, "2020-03")
    with pytest.raises(ValueError, match="base month"):
        deflator(cpi, months, "2020-02")
    with pytest.raises(ValueError, match="2020-04"):
        deflator(monthly([100.0, 101.0, 102.0]), pd.period_range("2020-01", periods=4, freq="M"), "2020-01")


def test_deflate_spreads_by_hand():
    real = deflate_spreads(add_spreads(panel()), monthly([100.0, 125.0, 200.0]), "2020-03")
    assert real["retail"].tolist() == pytest.approx([800.0, 800.0, 800.0])
    assert real["net_farm"].tolist() == pytest.approx([400.0, 400.0, 400.0])
    assert real["farm_to_retail"].tolist() == pytest.approx([400.0, 400.0, 400.0])
    assert real["cpi"].tolist() == [100.0, 125.0, 200.0]


def test_deflating_keeps_the_identity_and_the_shares():
    nominal = add_spreads(panel())
    real = deflate_spreads(nominal, monthly([100.0, 103.0, 111.0]), "2020-02")
    assert np.allclose(real["net_farm"] + real["farm_to_wholesale"] + real["wholesale_to_retail"], real["retail"])
    assert np.allclose(real[SHARE_COLUMNS], nominal[SHARE_COLUMNS])
    # In the base month real and nominal cents are equal.
    assert real.loc["2020-02", "retail"] == pytest.approx(nominal.loc["2020-02", "retail"])


def test_ratios_do_not_depend_on_the_base_month():
    nominal = add_spreads(panel())
    cpi = monthly([100.0, 103.0, 111.0])
    a = deflate_spreads(nominal, cpi, "2020-01")["retail"]
    b = deflate_spreads(nominal, cpi, "2020-03")["retail"]
    assert (a / a.iloc[0]).tolist() == pytest.approx((b / b.iloc[0]).tolist())


def test_flat_cpi_changes_nothing():
    nominal = add_spreads(panel())
    real = deflate_spreads(nominal, monthly([250.0] * 3), "2020-01")
    assert np.allclose(real[nominal.columns], nominal)


def test_period_table_of_real_values_keeps_the_share_columns():
    nominal = add_spreads(panel())
    real = deflate_spreads(nominal, monthly([100.0, 125.0, 200.0]), "2020-03")
    starts = ["2020-01", "2020-03"]
    a, b = summary_by_period(nominal, starts), summary_by_period(real, starts)
    assert np.allclose(a[SHARE_COLUMNS], b[SHARE_COLUMNS])
    assert b["retail"].tolist() == pytest.approx([800.0, 800.0])
    assert a["retail"].tolist() == pytest.approx([450.0, 800.0])


def test_fill_gaps_one_month_is_the_geometric_mean():
    filled, months = fill_gaps(monthly([100.0, np.nan, 121.0]))
    assert filled.tolist() == pytest.approx([100.0, 110.0, 121.0])
    assert months == [pd.Period("2020-02", freq="M")]


def test_fill_gaps_two_months_grow_at_a_constant_rate():
    filled, months = fill_gaps(monthly([1000.0, np.nan, np.nan, 1331.0]), max_gap=2)
    assert filled.tolist() == pytest.approx([1000.0, 1100.0, 1210.0, 1331.0])
    assert len(months) == 2


def test_fill_gaps_leaves_a_complete_series_unchanged():
    cpi = monthly([100.0, 100.3, 100.9])
    filled, months = fill_gaps(cpi)
    assert filled.tolist() == cpi.tolist()
    assert months == []


def test_fill_gaps_refuses_what_it_cannot_interpolate():
    with pytest.raises(ValueError, match="longer than 1"):
        fill_gaps(monthly([100.0, np.nan, np.nan, 103.0]))
    with pytest.raises(ValueError, match="starts or ends"):
        fill_gaps(monthly([100.0, 101.0, np.nan]))
    with pytest.raises(ValueError, match="starts or ends"):
        fill_gaps(monthly([np.nan, 101.0, 102.0]))
    broken = monthly([100.0, 101.0, 102.0]).drop(pd.Period("2020-02", freq="M"))
    with pytest.raises(ValueError, match="one row per calendar month"):
        fill_gaps(broken)


def test_load_cpi_reads_a_blank_month_as_missing(tmp_path):
    path = tmp_path / "CPIAUCSL.csv"
    path.write_text("observation_date,CPIAUCSL\n2025-09-01,324.245\n2025-10-01,\n2025-11-01,325.063\n", encoding="utf-8")
    cpi = load_cpi(path)
    assert cpi.index.equals(pd.period_range("2025-09", periods=3, freq="M"))
    assert np.isnan(cpi.iloc[1])
    filled, months = fill_gaps(cpi)
    assert filled.iloc[1] == pytest.approx((324.245 * 325.063) ** 0.5)
    assert [str(m) for m in months] == ["2025-10"]


def test_trend_per_year_recovers_a_known_slope():
    series = monthly([10.0 + 0.5 * k for k in range(36)])  # 0.5 a month is 6 a year
    assert trend_per_year(series) == pytest.approx(6.0)
