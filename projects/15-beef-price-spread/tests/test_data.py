from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from beef_spread.data import COLUMNS, check_panel, combine, load_current, load_historical, overlap_gap

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def make(months, retail, wholesale, net_farm, byproduct):
    index = pd.period_range(months[0], periods=len(retail), freq="M")
    frame = pd.DataFrame({"retail": retail, "wholesale": wholesale, "net_farm": net_farm, "byproduct": byproduct}, index=index)
    frame["gross_farm"] = frame["net_farm"] + frame["byproduct"]
    return frame[COLUMNS].astype(float)


def test_committed_files_load_and_join():
    historical = load_historical(RAW / "choice_beef_historical.csv")
    current = load_current(RAW / "choice_beef_current.csv")
    assert str(historical.index.min()) == "1970-01"
    assert len(current) == 24  # the current file holds the last 24 months
    panel = combine(historical, current)
    assert panel.index.is_monotonic_increasing and panel.index.is_unique
    assert len(panel) == len(pd.period_range(panel.index.min(), panel.index.max(), freq="M"))
    assert set(panel["source"]) == {"historical", "current"}


def test_known_values_from_the_published_files():
    # Read by eye from the ERS files downloaded on 2026-12-14.
    historical = load_historical(RAW / "choice_beef_historical.csv")
    current = load_current(RAW / "choice_beef_current.csv")
    assert historical.loc["1970-01", "retail"] == pytest.approx(98.5)
    assert historical.loc["1970-01", "net_farm"] == pytest.approx(61.4)
    assert historical.loc["1970-01", "byproduct"] == pytest.approx(6.0)
    # 1,008.5 is published with a thousands comma, which the loader has to remove.
    assert current.loc["2026-11", "retail"] == pytest.approx(1008.5)
    assert current.loc["2026-11", "net_farm"] == pytest.approx(483.9)


def test_current_file_drops_annual_and_quarterly_rows(tmp_path):
    text = (
        "Year,Period,Period_Number,Data_Item,Value,Units\n"
        "2025,Annual,17,Choice beef retail value,900,c\n"
        "2025,\"Quarter 1, January-March\",13,Choice beef retail value,901,c\n"
        "2025,January,1,Choice beef retail value,\"1,002.5\",c\n"
        "2025,January,1,Choice beef wholesale value,600,c\n"
        "2025,January,1,Choice beef net farm value,500,c\n"
        "2025,January,1,Choice beef gross farm value,540,c\n"
        "2025,January,1,Choice beef byproduct allowance,40,c\n"
        ",,,,,\n"
    )
    path = tmp_path / "current.csv"
    path.write_text(text, encoding="utf-8")
    frame = load_current(path)
    assert list(frame.index.astype(str)) == ["2025-01"]
    assert frame.loc["2025-01", "retail"] == 1002.5
    assert frame.loc["2025-01", "byproduct"] == 40


def test_combine_extends_and_keeps_the_historical_values_in_the_overlap():
    historical = make(["2025-01"], [100, 102, 104], [60, 61, 62], [50, 51, 52], [5, 5, 5])
    current = make(["2025-02"], [102.04, 104.0, 107.0], [61, 62, 63], [51, 52, 53], [5, 5, 5])
    panel = combine(historical, current)
    assert list(panel.index.astype(str)) == ["2025-01", "2025-02", "2025-03", "2025-04"]
    assert panel.loc["2025-02", "retail"] == 102  # historical value kept
    assert panel.loc["2025-04", "retail"] == 107
    assert list(panel["source"]) == ["historical"] * 3 + ["current"]
    assert overlap_gap(historical, current)["retail"] == pytest.approx(0.04)


def test_combine_stops_when_the_files_disagree():
    historical = make(["2025-01"], [100, 102], [60, 61], [50, 51], [5, 5])
    current = make(["2025-02"], [103, 104], [61, 62], [51, 52], [5, 5])
    with pytest.raises(ValueError, match="disagree"):
        combine(historical, current)


def test_combine_needs_an_overlap():
    historical = make(["2025-01"], [100, 102], [60, 61], [50, 51], [5, 5])
    current = make(["2025-06"], [103, 104], [61, 62], [51, 52], [5, 5])
    with pytest.raises(ValueError, match="share no month"):
        combine(historical, current)


def test_check_panel_catches_gaps_missing_values_and_broken_identity():
    good = make(["2025-01"], [100, 102, 104], [60, 61, 62], [50, 51, 52], [5, 5, 5])
    check_panel(good)
    with pytest.raises(ValueError, match="missing or repeated month"):
        check_panel(good.drop(good.index[1]))
    holed = good.copy()
    holed.iloc[1, 0] = np.nan
    with pytest.raises(ValueError, match="missing value"):
        check_panel(holed)
    broken = good.copy()
    broken["gross_farm"] += 1
    with pytest.raises(ValueError, match="byproducts"):
        check_panel(broken)
