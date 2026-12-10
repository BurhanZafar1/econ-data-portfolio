"""Check the IMF benchmark prices against a second public source.

The second source is the World Bank Commodity Price Data (the Pink Sheet). The
two sources quote different markets, so their levels differ. What can be
compared is the month to month percent change: if both follow the same world
market, the changes should be close in most months, and the history of the gap
between them says how large a disagreement is ordinary.
"""

from __future__ import annotations

import pandas as pd

# Pink Sheet column header -> column name used in this project.
PINK_SHEET_COLUMNS = {
    "Soybeans": "soybeans",
    "Soybean meal": "meal",
    "Soybean oil": "oil",
}


def parse_pink_sheet_rows(rows: list[tuple]) -> pd.DataFrame:
    """Turn the rows of the "Monthly Prices" sheet into a monthly price panel.

    rows are tuples of cell values. The header row is the one that holds every
    name in PINK_SHEET_COLUMNS; data rows start with a label such as "1992M01".
    Raises ValueError if the header is not found, a unit is not $/mt, or a
    price is not a number.
    """
    header_at = next(
        (i for i, row in enumerate(rows) if set(PINK_SHEET_COLUMNS) <= {c for c in row if isinstance(c, str)}),
        None,
    )
    if header_at is None:
        raise ValueError("Pink Sheet header row with the soybean columns was not found")
    header, units = rows[header_at], rows[header_at + 1]
    position = {name: header.index(label) for label, name in PINK_SHEET_COLUMNS.items()}
    for name, at in position.items():
        if str(units[at]).strip() != "($/mt)":
            raise ValueError(f"unexpected unit for {name}: {units[at]!r}")

    records = {}
    for row in rows[header_at + 2 :]:
        label = row[0]
        if not isinstance(label, str) or len(label) != 7 or label[4] != "M":
            continue
        month = pd.Timestamp(year=int(label[:4]), month=int(label[5:]), day=1)
        values = {name: row[at] for name, at in position.items()}
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values.values()):
            raise ValueError(f"non numeric price in {label}: {values}")
        records[month] = {name: float(v) for name, v in values.items()}
    panel = pd.DataFrame.from_dict(records, orient="index").sort_index()
    panel.index.name = "month"
    return panel[list(PINK_SHEET_COLUMNS.values())]


def load_pink_sheet(raw_dir) -> pd.DataFrame:
    """Load the committed Pink Sheet extract (USD per metric ton, monthly)."""
    panel = pd.read_csv(raw_dir / "pink_sheet_soy_complex.csv", parse_dates=["month"]).set_index("month")
    return panel[list(PINK_SHEET_COLUMNS.values())].astype(float)


def change_gap(primary: pd.Series, second: pd.Series) -> pd.DataFrame:
    """Monthly percent change in each source and the gap between them.

    gap_pp = percent change in primary minus percent change in second, in
    percentage points. ratio = primary level divided by second level. Only
    months present in both sources are kept; the first month has no change and
    is dropped.
    """
    both = pd.concat([primary.rename("primary"), second.rename("second")], axis=1, join="inner").sort_index()
    out = pd.DataFrame(index=both.index)
    out["primary"] = both["primary"]
    out["second"] = both["second"]
    out["ratio"] = both["primary"] / both["second"]
    out["primary_change_pct"] = 100 * both["primary"].pct_change()
    out["second_change_pct"] = 100 * both["second"].pct_change()
    out["gap_pp"] = out["primary_change_pct"] - out["second_change_pct"]
    return out.iloc[1:]


def check_months(gap: pd.DataFrame, history_end: str, months: list[str]) -> pd.DataFrame:
    """Judge the gap in each checked month against the gaps up to history_end.

    For each checked month the table gives both changes, the gap, and the share
    of history months whose absolute gap was at least as large. A share near
    zero means the two sources disagree more than they almost ever have.
    same_direction is True when both sources moved the same way.
    """
    history = gap.loc[:history_end, "gap_pp"].abs()
    if history.empty:
        raise ValueError("no history months before the checked months")
    rows = []
    for month in months:
        row = gap.loc[pd.Timestamp(month)]
        rows.append(
            {
                "month": f"{pd.Timestamp(month):%Y-%m}",
                "primary": row["primary"],
                "second": row["second"],
                "primary_change_pct": row["primary_change_pct"],
                "second_change_pct": row["second_change_pct"],
                "gap_pp": row["gap_pp"],
                "same_direction": bool(row["primary_change_pct"] * row["second_change_pct"] > 0),
                "history_months": int(len(history)),
                "history_sd_gap_pp": float(gap.loc[:history_end, "gap_pp"].std(ddof=1)),
                "history_max_abs_gap_pp": float(history.max()),
                "share_of_history_with_gap_at_least_as_large_pct": float(100 * (history >= abs(row["gap_pp"])).mean()),
                "ratio": row["ratio"],
                "history_ratio_min": float(gap.loc[:history_end, "ratio"].min()),
                "history_ratio_max": float(gap.loc[:history_end, "ratio"].max()),
            }
        )
    return pd.DataFrame(rows)
