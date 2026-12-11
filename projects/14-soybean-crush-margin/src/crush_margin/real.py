"""Express a nominal dollar series in the dollars of one base month, using the CPI."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# Consumer Price Index for All Urban Consumers, all items, US city average,
# seasonally adjusted, 1982 to 1984 = 100 (US Bureau of Labor Statistics, via FRED).
CPI_SERIES = "CPIAUCSL"


def load_cpi(raw_dir: Path) -> pd.Series:
    """Return the monthly CPI as downloaded, gaps included (missing months are nan)."""
    frame = pd.read_csv(raw_dir / f"{CPI_SERIES}.csv", parse_dates=["observation_date"])
    cpi = frame.set_index("observation_date")[CPI_SERIES].astype(float).sort_index()
    cpi.index.name = "month"
    return cpi


def fill_gaps(cpi: pd.Series, max_gap: int = 1) -> tuple[pd.Series, list[pd.Timestamp]]:
    """Fill missing months inside the series by a constant monthly growth rate.

    A gap between two published months is filled so that the index grows at the
    same rate in every month of the gap (a straight line in logs). For a one
    month gap that is the geometric mean of the two neighbours. Returns the
    filled series and the months that were filled, so the caller can report them.

    Raises ValueError if the index is not one row per calendar month, if the
    first or last month is missing (nothing to interpolate between), or if a run
    of missing months is longer than max_gap.
    """
    expected = pd.date_range(cpi.index.min(), cpi.index.max(), freq="MS")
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
    position = pd.Series(np.arange(len(cpi), dtype=float), index=cpi.index)
    known = ~missing
    filled_log = np.interp(position, position[known], np.log(cpi[known]))
    filled = pd.Series(np.exp(filled_log), index=cpi.index, name=cpi.name)
    filled[known] = cpi[known]  # published values pass through exactly
    return filled, list(cpi.index[missing])


def deflate(nominal: pd.Series, cpi: pd.Series, base_month: str) -> pd.Series:
    """Convert nominal dollars to dollars of base_month.

    real_t = nominal_t * CPI_base / CPI_t

    In the base month the real and nominal values are equal. Raises ValueError
    if the CPI does not cover every month of the nominal series or the base month.
    """
    base = pd.Timestamp(base_month)
    if base not in cpi.index or pd.isna(cpi.loc[base]):
        raise ValueError(f"no CPI value for the base month {base:%Y-%m}")
    aligned = cpi.reindex(nominal.index)
    if aligned.isna().any():
        first = aligned.index[aligned.isna()][0]
        raise ValueError(f"no CPI value for {first:%Y-%m}")
    return nominal * cpi.loc[base] / aligned
