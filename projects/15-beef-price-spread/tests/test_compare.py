from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from beef_spread.compare import gap, side_by_side, yearly_means
from beef_spread.data import combine, item_names, load_current, load_historical
from beef_spread.spread import SHARE_COLUMNS, add_spreads

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def test_item_names_differ_only_in_prefix_and_byproduct_wording():
    assert item_names("beef", current=False)["Choice beef byproduct value"] == "byproduct"
    assert item_names("beef", current=True)["Choice beef byproduct allowance"] == "byproduct"
    assert item_names("pork", current=False)["Pork net farm value"] == "net_farm"
    assert sorted(item_names("pork", current=True).values()) == sorted(item_names("beef", current=False).values())
    with pytest.raises(ValueError, match="unknown species"):
        item_names("lamb", current=False)


def test_pork_files_load_and_join():
    historical = load_historical(RAW / "pork_historical.csv", "pork")
    current = load_current(RAW / "pork_current.csv", "pork")
    # Read by eye from the ERS files downloaded on 2026-12-17.
    assert historical.loc["1970-01", "retail"] == pytest.approx(81.4)
    assert historical.loc["1970-01", "net_farm"] == pytest.approx(48.0)
    assert historical.loc["1970-01", "byproduct"] == pytest.approx(4.3)
    assert current.loc["2026-11", "retail"] == pytest.approx(474.8)
    assert current.loc["2026-11", "net_farm"] == pytest.approx(75.6)
    assert len(current) == 24
    panel = combine(historical, current)
    beef = combine(load_historical(RAW / "choice_beef_historical.csv"), load_current(RAW / "choice_beef_current.csv"))
    assert panel.index.equals(beef.index)


def test_pork_farm_share_matches_the_share_ers_publishes():
    # The current pork file prints the farmers' share of the retail value in percent.
    # 2026-11: 75.6 / 474.8 = 15.9 percent, which is what ERS prints.
    panel = combine(load_historical(RAW / "pork_historical.csv", "pork"), load_current(RAW / "pork_current.csv", "pork"))
    spreads = add_spreads(panel)
    assert spreads.loc["2026-11", "farm_share"] == pytest.approx(75.6 / 474.8)
    raw = pd.read_csv(RAW / "pork_current.csv", encoding="utf-8-sig").dropna(how="all")
    row = raw[(raw["Data_Item"] == "Pork farmers' share of retail value") & (raw["Year"] == 2026) & (raw["Period_Number"] == 11)]
    assert float(row["Value"].iloc[0]) == pytest.approx(100 * 75.6 / 474.8, abs=0.06)


def test_the_beef_loader_does_not_read_a_pork_file():
    with pytest.raises(ValueError, match="no rows"):
        load_historical(RAW / "pork_historical.csv", "beef")


def test_side_by_side_prefixes_and_keeps_values():
    index = pd.Index(["1970-01", "1980-01"], name="first_month")
    beef = pd.DataFrame({"farm_share": [0.6, 0.5], "retail": [100.0, 200.0]}, index=index)
    pork = pd.DataFrame({"farm_share": [0.5, 0.3], "retail": [80.0, 150.0]}, index=index)
    table = side_by_side({"beef": beef, "pork": pork}, ["farm_share"])
    assert list(table.columns) == ["beef_farm_share", "pork_farm_share"]
    assert table.loc["1980-01", "pork_farm_share"] == 0.3
    assert np.allclose(gap(table, "farm_share", "beef", "pork"), [0.1, 0.2])


def test_side_by_side_refuses_tables_that_cover_different_rows():
    beef = pd.DataFrame({"farm_share": [0.6, 0.5]}, index=["1970-01", "1980-01"])
    pork = pd.DataFrame({"farm_share": [0.5, 0.3]}, index=["1970-01", "1990-01"])
    with pytest.raises(ValueError, match="same rows"):
        side_by_side({"beef": beef, "pork": pork}, ["farm_share"])
    with pytest.raises(ValueError, match="no column"):
        side_by_side({"beef": beef, "pork": beef}, ["retail"])
    with pytest.raises(ValueError, match="no tables"):
        side_by_side({}, ["farm_share"])


def test_yearly_means_counts_the_months_of_an_incomplete_year():
    index = pd.period_range("2025-11", periods=5, freq="M")
    monthly = pd.DataFrame({"farm_share": [0.2, 0.4, 0.1, 0.2, 0.3]}, index=index)
    yearly = yearly_means(monthly, ["farm_share"])
    assert list(yearly.index) == [2025, 2026]
    assert list(yearly["months"]) == [2, 3]
    assert yearly.loc[2025, "farm_share"] == pytest.approx(0.3)
    assert yearly.loc[2026, "farm_share"] == pytest.approx(0.2)
    assert set(SHARE_COLUMNS) == {"farm_share", "packer_share", "retail_share"}


def test_ratio_to_first_by_hand():
    from beef_spread.compare import ratio_to_first

    table = pd.DataFrame({"a": [200.0, 100.0, 300.0], "b": [4.0, 5.0, 2.0], "other": [0.0, 1.0, 2.0]}, index=["x", "y", "z"])
    out = ratio_to_first(table, ["a", "b"])
    assert list(out.columns) == ["a", "b"]
    assert out.index.equals(table.index)
    np.testing.assert_allclose(out["a"], [1.0, 0.5, 1.5])
    np.testing.assert_allclose(out["b"], [1.0, 1.25, 0.5])


def test_ratio_to_first_is_unchanged_by_a_common_scale():
    from beef_spread.compare import ratio_to_first

    table = pd.DataFrame({"a": [3.0, 7.0, 11.0]})
    np.testing.assert_allclose(ratio_to_first(table * 8.9, ["a"]), ratio_to_first(table, ["a"]))


@pytest.mark.parametrize("first", [0.0, -1.0, float("nan")])
def test_ratio_to_first_rejects_a_bad_base(first):
    from beef_spread.compare import ratio_to_first

    with pytest.raises(ValueError):
        ratio_to_first(pd.DataFrame({"a": [first, 2.0]}), ["a"])


def test_ratio_to_first_rejects_an_empty_table():
    from beef_spread.compare import ratio_to_first

    with pytest.raises(ValueError):
        ratio_to_first(pd.DataFrame({"a": []}), ["a"])
