import numpy as np
import pandas as pd
import pytest

from beef_spread.spread import SHARE_COLUMNS, add_spreads, period_label, share_change, summary_by_period


def panel():
    index = pd.period_range("2000-01", periods=4, freq="M")
    return pd.DataFrame(
        {"retail": [400.0, 400.0, 500.0, 500.0], "wholesale": [240.0, 260.0, 300.0, 250.0], "net_farm": [200.0, 220.0, 250.0, 200.0]},
        index=index,
    )


def test_spreads_and_shares_by_hand():
    out = add_spreads(panel())
    first = out.iloc[0]
    assert first["farm_to_wholesale"] == 40
    assert first["wholesale_to_retail"] == 160
    assert first["farm_to_retail"] == 200
    assert first["farm_share"] == 0.5
    assert first["packer_share"] == 0.1
    assert first["retail_share"] == 0.4


def test_three_parts_add_up_to_the_retail_value():
    out = add_spreads(panel())
    assert np.allclose(out["net_farm"] + out["farm_to_wholesale"] + out["wholesale_to_retail"], out["retail"])
    assert np.allclose(out[SHARE_COLUMNS].sum(axis=1), 1.0)
    assert np.allclose(out["farm_to_wholesale"] + out["wholesale_to_retail"], out["farm_to_retail"])


def test_period_label():
    starts = ["2000-01", "2000-03"]
    assert period_label(pd.Period("2000-02", freq="M"), starts) == "2000-01"
    assert period_label(pd.Period("2000-03", freq="M"), starts) == "2000-03"
    with pytest.raises(ValueError):
        period_label(pd.Period("1999-12", freq="M"), starts)


def test_summary_by_period_by_hand():
    table = summary_by_period(add_spreads(panel()), ["2000-01", "2000-03"])
    assert list(table["months"]) == [2, 2]
    assert list(table["last_month"]) == ["2000-02", "2000-04"]
    assert table.loc["2000-01", "farm_share"] == pytest.approx((0.5 + 0.55) / 2)
    assert table.loc["2000-03", "farm_to_retail"] == pytest.approx(275)
    assert np.allclose(table[SHARE_COLUMNS].sum(axis=1), 1.0)


def test_share_change_sums_to_zero():
    change = share_change(add_spreads(panel()), ("2000-01", "2000-02"), ("2000-03", "2000-04"))
    assert change["farm_share"] == pytest.approx(0.45 - 0.525)
    assert change.sum() == pytest.approx(0.0, abs=1e-12)
