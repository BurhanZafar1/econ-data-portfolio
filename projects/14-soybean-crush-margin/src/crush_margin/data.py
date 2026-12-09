"""Load the three IMF benchmark price series downloaded from FRED."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

# FRED series id -> column name. All three are monthly averages in nominal
# US dollars per metric ton (IMF Primary Commodity Prices).
SERIES = {
    "PSOYBUSDM": "soybeans",
    "PSMEAUSDM": "meal",
    "PSOILUSDM": "oil",
}
ALL_SERIES = tuple(SERIES)


def load_prices(raw_dir: Path) -> pd.DataFrame:
    """Return a monthly panel with columns soybeans, meal and oil (USD per metric ton).

    Raises ValueError if a month is missing or a price is not positive, because
    every later number assumes a complete monthly panel.
    """
    columns = []
    for series, name in SERIES.items():
        frame = pd.read_csv(raw_dir / f"{series}.csv", parse_dates=["observation_date"])
        columns.append(frame.set_index("observation_date")[series].rename(name))
    prices = pd.concat(columns, axis=1).sort_index()
    prices.index.name = "month"
    check_panel(prices)
    return prices


def check_panel(prices: pd.DataFrame) -> None:
    """Stop on gaps, missing values or non positive prices."""
    if prices.isna().any().any():
        raise ValueError("missing price in the monthly panel")
    if (prices <= 0).any().any():
        raise ValueError("non positive price in the monthly panel")
    expected = pd.date_range(prices.index.min(), prices.index.max(), freq="MS")
    if not prices.index.equals(expected):
        raise ValueError("the panel is not one row per calendar month")
