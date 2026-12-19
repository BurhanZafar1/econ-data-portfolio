"""Put the tables of two species side by side.

Beef and pork are loaded into panels with the same column names, so the same
spread and pass through functions run on both. The helpers here only line the
results up; they compute nothing new.
"""

from __future__ import annotations

import pandas as pd


def side_by_side(tables: dict[str, pd.DataFrame], columns: list[str]) -> pd.DataFrame:
    """Join the chosen columns of several tables, prefixing each with its key.

    Every table must have exactly the same index (the same periods or years in the
    same order), so that a row never compares different spans of time.
    """
    if not tables:
        raise ValueError("no tables to compare")
    names = list(tables)
    first = tables[names[0]]
    parts = []
    for name in names:
        table = tables[name]
        if not table.index.equals(first.index):
            raise ValueError(f"the table for {name!r} does not cover the same rows as {names[0]!r}")
        missing = [c for c in columns if c not in table.columns]
        if missing:
            raise ValueError(f"the table for {name!r} has no column {missing}")
        parts.append(table[columns].add_prefix(f"{name}_"))
    return pd.concat(parts, axis=1)


def yearly_means(monthly: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Mean of monthly values by calendar year, with the number of months in each year."""
    grouped = monthly.groupby(monthly.index.year)
    out = grouped[columns].mean()
    out.insert(0, "months", grouped.size())
    out.index.name = "year"
    return out


def gap(table: pd.DataFrame, column: str, first: str, second: str) -> pd.Series:
    """first_column minus second_column for a table made by side_by_side."""
    return table[f"{first}_{column}"] - table[f"{second}_{column}"]


def ratio_to_first(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Each row of the chosen columns divided by the first row, so the first row is one.

    Used to read a period table as "times the level of the first period". Raises
    ValueError if the table is empty or a first row value is zero, negative or
    missing, since a ratio to such a base says nothing.
    """
    if table.empty:
        raise ValueError("the table has no rows")
    base = table[columns].iloc[0]
    if base.isna().any() or (base <= 0).any():
        raise ValueError("the first row must be positive in every chosen column")
    return table[columns] / base
