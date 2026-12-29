"""Read the CSV files of the Kenneth R. French Data Library.

Each file has a few lines of description, a header line that starts with a comma,
then one line per period. Monthly files give the period as YYYYMM and are followed
by a block of annual rows (YYYY); daily files give YYYYMMDD. Values are percent
returns. Missing values are printed as -99.99 or -999.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

MISSING = (-99.99, -999.0)


def parse_french_csv(text: str, frequency: str) -> pd.DataFrame:
    """Return the monthly or daily block of a French library CSV as a data frame.

    `frequency` is "monthly" (index: month end dates) or "daily" (index: dates).
    Column names are stripped of spaces. Rows of any other frequency are dropped.
    """
    digits = {"monthly": 6, "daily": 8}[frequency]
    row = re.compile(r"^\s*(\d{%d})\s*,(.*)$" % digits)
    columns = None
    dates, values = [], []
    for line in text.splitlines():
        if columns is None:
            if line.startswith(","):
                columns = [c.strip() for c in line.split(",")[1:]]
            continue
        m = row.match(line)
        if m is None:
            if dates and not line.strip():
                break  # the first blank line after the data ends the block
            continue
        dates.append(m.group(1))
        values.append([float(v) for v in m.group(2).split(",")])
    if columns is None or not dates:
        raise ValueError(f"no {frequency} rows found")
    frame = pd.DataFrame(values, columns=columns)
    fmt = "%Y%m" if frequency == "monthly" else "%Y%m%d"
    index = pd.to_datetime(dates, format=fmt)
    if frequency == "monthly":
        index = index + pd.offsets.MonthEnd(0)
    frame.index = index
    frame.index.name = "date"
    return frame.replace(list(MISSING), np.nan)
