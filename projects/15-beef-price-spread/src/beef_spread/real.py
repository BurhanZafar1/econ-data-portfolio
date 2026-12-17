"""State the beef values and spreads in the cents of one base month, using the CPI.

    real_t = nominal_t * CPI_base / CPI_t

Every value of a month is multiplied by the same factor, so the three parts still
add up to the retail value and the shares of the retail value do not change. Only
the cents columns change.

The gap fill follows `src/crush_margin/real.py` in project 14 (the CPI has no value
for 2025-10), rewritten here for a monthly period index so that this project runs
on its own.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# Consumer Price Index for All Urban Consumers, all items, US city average,
# seasonally adjusted, 1982 to 1984 = 100 (US Bureau of Labor Statistics, via FRED).
CPI_SERIES = "CPIAUCSL"
CENTS_COLUMNS = ["retail", "wholesale", "net_farm", "farm_to_wholesale", "wholesale_to_retail", "farm_to_retail"]


def load_cpi(path: Path) -> pd.Series:
    """Return the monthly CPI as downloaded, indexed by month. Blank months are nan."""
    frame = pd.read_csv(path, parse_dates=["observation_date"])
    cpi = pd.Series(
        pd.to_numeric(frame[CPI_SERIES], errors="coerce").to_numpy(dtype=float),
        index=pd.PeriodIndex(frame["observation_date"], freq="M", name="month"),
        name=CPI_SERIES,
    )
    return cpi.sort_index()


def fill_gaps(cpi: pd.Series, max_gap: int = 1) -> tuple[pd.Series, list[pd.Period]]:
    """Fill missing months inside the series by a constant monthly growth rate.

    A gap between two published months is filled so that the index grows at the
    same rate in every month of the gap (a straight line in logs). For a one
    month gap that is the geometric mean of the two neighbours. Returns the
    filled series and the months that were filled, so the caller can report them.

    Raises ValueError if the index is not one row per calendar month, if the
    first or last month is missing (nothing to interpolate between), or if a run
    of missing months is longer than max_gap.
    """
    expected = pd.period_range(cpi.index.min(), cpi.index.max(), freq="M")
    if not cpi.index.equals(expected):
        raise ValueError("the CPI series is not one row per calendar month")
    if (cpi.dropna() <= 0).any():
        raise ValueError("non positive CPI value")
    missing = cpi.isna()
    if missing.iloc[0] or missing.iloc[-1]:
        raise ValueError("the CPI series starts or ends with a missing month")
    run = missing.astype(int).groupby((~missing).cumsum()).sum()
    if run.max() > max_gap:
        raise ValueError(f"a run of {int(run.max())} missing CPI months is longer than {max_gap}")
    position = np.arange(len(cpi), dtype=float)
    known = (~missing).to_numpy()
    values = cpi.to_numpy(dtype=float)
    filled = values.copy()  # published values pass through exactly
    filled[~known] = np.exp(np.interp(position[~known], position[known], np.log(values[known])))
    return pd.Series(filled, index=cpi.index, name=cpi.name), list(cpi.index[missing])


def deflator(cpi: pd.Series, months: pd.PeriodIndex, base_month: str) -> pd.Series:
    """CPI_base / CPI_t for every month in months. Equal to one in the base month.

    Raises ValueError if the CPI has no value for the base month or for any month.
    """
    base = pd.Period(base_month, freq="M")
    if base not in cpi.index or pd.isna(cpi.loc[base]):
        raise ValueError(f"no CPI value for the base month {base}")
    aligned = cpi.reindex(months)
    if aligned.isna().any():
        raise ValueError(f"no CPI value for {aligned.index[aligned.isna()][0]}")
    return cpi.loc[base] / aligned


def deflate_spreads(spreads: pd.DataFrame, cpi: pd.Series, base_month: str) -> pd.DataFrame:
    """Convert the cents columns of the spreads table to cents of base_month.

    Shares and any other column pass through unchanged. The CPI of each month is
    added as the column ``cpi``.
    """
    factor = deflator(cpi, spreads.index, base_month)
    out = spreads.copy()
    columns = [c for c in CENTS_COLUMNS if c in out.columns]
    out[columns] = out[columns].mul(factor, axis=0)
    out["cpi"] = cpi.reindex(spreads.index)
    return out


def trend_per_year(series: pd.Series) -> float:
    """Least squares slope of a monthly series on time, per year. A description, no test."""
    years = np.arange(len(series), dtype=float) / 12.0
    return float(np.polyfit(years, series.to_numpy(dtype=float), 1)[0])
