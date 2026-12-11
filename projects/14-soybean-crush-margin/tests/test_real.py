import numpy as np
import pandas as pd
import pytest

from crush_margin.real import deflate, fill_gaps


def monthly(values, start="2020-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_deflate_hand_calculation():
    # Prices double between the first and last month, so one early dollar is two late dollars.
    cpi = monthly([100.0, 125.0, 200.0])
    real = deflate(monthly([1.0, 1.0, 1.0]), cpi, "2020-03")
    assert real.tolist() == pytest.approx([2.0, 1.6, 1.0])


def test_deflate_equals_nominal_in_base_month():
    cpi = monthly([100.0, 103.0, 109.0, 111.0])
    nominal = monthly([0.5, 0.7, 0.9, 1.1])
    assert deflate(nominal, cpi, "2020-02").loc["2020-02-01"] == pytest.approx(0.7)


def test_deflate_ratio_does_not_depend_on_base_month():
    cpi = monthly([100.0, 103.0, 109.0, 111.0])
    nominal = monthly([0.5, 0.7, 0.9, 1.1])
    a = deflate(nominal, cpi, "2020-01")
    b = deflate(nominal, cpi, "2020-04")
    assert (a / a.iloc[0]).tolist() == pytest.approx((b / b.iloc[0]).tolist())


def test_deflate_with_flat_cpi_changes_nothing():
    nominal = monthly([0.5, 0.7, 0.9])
    assert deflate(nominal, monthly([250.0] * 3), "2020-01").tolist() == pytest.approx(nominal.tolist())


def test_deflate_rejects_a_month_without_cpi():
    cpi = monthly([100.0, np.nan, 104.0])
    with pytest.raises(ValueError, match="2020-02"):
        deflate(monthly([1.0, 1.0, 1.0]), cpi, "2020-03")
    with pytest.raises(ValueError, match="base month"):
        deflate(monthly([1.0, 1.0, 1.0]), cpi, "2020-02")
    with pytest.raises(ValueError, match="2020-04"):
        deflate(monthly([1.0, 1.0, 1.0, 1.0]), monthly([100.0, 101.0, 102.0]), "2020-01")


def test_fill_gaps_one_month_is_the_geometric_mean():
    filled, months = fill_gaps(monthly([100.0, np.nan, 121.0]))
    assert filled.tolist() == pytest.approx([100.0, 110.0, 121.0])
    assert months == [pd.Timestamp("2020-02-01")]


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
    broken = monthly([100.0, 101.0, 102.0]).drop(pd.Timestamp("2020-02-01"))
    with pytest.raises(ValueError, match="one row per calendar month"):
        fill_gaps(broken)
