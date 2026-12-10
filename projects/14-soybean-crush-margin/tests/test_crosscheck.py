import numpy as np
import pandas as pd
import pytest

from conftest import ROOT
from crush_margin.crosscheck import change_gap, check_months, load_pink_sheet, parse_pink_sheet_rows


def sheet_rows():
    # A small copy of the layout of the "Monthly Prices" sheet.
    return [
        ("World Bank Commodity Price Data (The Pink Sheet)", None, None, None, None),
        ("Updated on December 02, 2026", None, None, None, None),
        (None, "Crude oil, average", "Soybeans", "Soybean oil", "Soybean meal"),
        (None, "($/bbl)", "($/mt)", "($/mt)", "($/mt)"),
        ("1960M01", 1.6, 94, 204, 92),
        ("1960M02", 1.6, 91, 201, 90.5),
        (None, None, None, None, None),
    ]


def test_parse_pink_sheet_rows_reads_columns_by_name():
    panel = parse_pink_sheet_rows(sheet_rows())
    assert list(panel.columns) == ["soybeans", "meal", "oil"]
    assert list(panel.index) == [pd.Timestamp("1960-01-01"), pd.Timestamp("1960-02-01")]
    assert panel.loc["1960-02-01"].tolist() == [91.0, 90.5, 201.0]


def test_parse_pink_sheet_rows_rejects_wrong_unit_missing_value_and_missing_header():
    rows = sheet_rows()
    wrong_unit = rows[:3] + [(None, "($/bbl)", "($/mt)", "($/kg)", "($/mt)")] + rows[4:]
    with pytest.raises(ValueError, match="unit"):
        parse_pink_sheet_rows(wrong_unit)
    missing = rows[:5] + [("1960M02", 1.6, 91, "…", 90.5)]
    with pytest.raises(ValueError, match="non numeric"):
        parse_pink_sheet_rows(missing)
    with pytest.raises(ValueError, match="header"):
        parse_pink_sheet_rows(rows[:2] + rows[4:])


def test_change_gap_hand_calculation():
    months = pd.date_range("2026-07-01", periods=3, freq="MS")
    primary = pd.Series([100.0, 110.0, 99.0], index=months)
    second = pd.Series([200.0, 210.0, 210.0], index=months)
    gap = change_gap(primary, second)
    assert len(gap) == 2  # the first month has no change
    assert gap["primary_change_pct"].tolist() == pytest.approx([10.0, -10.0])
    assert gap["second_change_pct"].tolist() == pytest.approx([5.0, 0.0])
    assert gap["gap_pp"].tolist() == pytest.approx([5.0, -10.0])
    assert gap["ratio"].tolist() == pytest.approx([110 / 210, 99 / 210])


def test_change_gap_is_zero_when_sources_differ_by_a_constant_factor():
    months = pd.date_range("2020-01-01", periods=30, freq="MS")
    primary = pd.Series(np.random.default_rng(3).uniform(200, 500, 30), index=months)
    gap = change_gap(primary, 1.25 * primary)
    assert gap["gap_pp"].abs().max() == pytest.approx(0.0, abs=1e-9)
    assert gap["ratio"].tolist() == pytest.approx([0.8] * 29)


def test_change_gap_keeps_only_common_months():
    primary = pd.Series([1.0, 2.0, 3.0], index=pd.date_range("2020-01-01", periods=3, freq="MS"))
    second = pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.date_range("2020-02-01", periods=4, freq="MS"))
    assert list(change_gap(primary, second).index) == [pd.Timestamp("2020-03-01")]


def test_check_months_ranks_the_gap_against_history():
    months = pd.date_range("2025-01-01", periods=7, freq="MS")
    # The second source never moves, so the gap equals the primary change:
    # history gaps +10, -10, +10, -10 (to within rounding), then +50 and 0.
    primary = pd.Series([100.0, 110.0, 99.0, 108.9, 98.01, 147.015, 147.015], index=months)
    second = pd.Series(100.0, index=months)
    table = check_months(change_gap(primary, second), "2025-05", ["2025-06", "2025-07"]).set_index("month")
    assert table.loc["2025-06", "gap_pp"] == pytest.approx(50.0)
    assert table.loc["2025-06", "history_months"] == 4
    assert table.loc["2025-06", "history_max_abs_gap_pp"] == pytest.approx(10.0)
    assert table.loc["2025-06", "share_of_history_with_gap_at_least_as_large_pct"] == pytest.approx(0.0)
    assert table.loc["2025-07", "gap_pp"] == pytest.approx(0.0)
    assert table.loc["2025-07", "share_of_history_with_gap_at_least_as_large_pct"] == pytest.approx(100.0)
    assert not table.loc["2025-06", "same_direction"]  # the second source did not move


def test_check_months_needs_history():
    months = pd.date_range("2025-01-01", periods=3, freq="MS")
    gap = change_gap(pd.Series([1.0, 2.0, 3.0], index=months), pd.Series([1.0, 2.0, 3.0], index=months))
    with pytest.raises(ValueError):
        check_months(gap, "2024-12", ["2025-03"])


def test_committed_pink_sheet_extract_loads():
    pink = load_pink_sheet(ROOT / "data" / "raw")
    assert list(pink.columns) == ["soybeans", "meal", "oil"]
    assert pink.index.min() == pd.Timestamp("1992-01-01")
    assert pink.index.equals(pd.date_range(pink.index.min(), pink.index.max(), freq="MS"))
    assert (pink > 0).all().all()
    assert pink.index.max() >= pd.Timestamp("2026-10-01")
