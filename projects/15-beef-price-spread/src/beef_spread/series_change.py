"""Two descriptive checks on a fall in a spread: how much of it is the price level,
and whether it looks like one step or a slow move.

A spread stated in real cents can fall for two reasons that the real series alone
does not separate: the spread in the cents of the day fell, or it stood still while
the price level rose. `log_change_parts` splits the change between two years into
those two parts.

A change in how a series is built (a new price source, a new set of cuts) enters
the data in one month, unless the publisher has recalculated the earlier values.
`fit_ramp` fits a move from one level to another that takes `length` months and
searches over the starting month and the length. A length of one month is a step.
The fit describes the shape of the series. It is not a test, and a slow move does
not rule out a change in method that was phased in or smoothed afterwards.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def log_change_parts(nominal: pd.Series, real: pd.Series, first_year: int, last_year: int) -> dict[str, float]:
    """Split the log change in the yearly mean of a real series between two years.

    The price level of a year is taken as the yearly mean of the nominal series
    divided by the yearly mean of the real series, so that

        log change of real = log change of nominal - log change of price level

    holds exactly. Returns the two yearly means of each series and the three log
    changes. Both years need twelve months and positive means.
    """
    if not nominal.index.equals(real.index):
        raise ValueError("the nominal and the real series cover different months")
    out: dict[str, float] = {}
    for label, year in [("first", first_year), ("last", last_year)]:
        mask = nominal.index.year == year
        if mask.sum() != 12:
            raise ValueError(f"{year} has {int(mask.sum())} months, twelve are needed")
        out[f"nominal_{label}"] = float(nominal[mask].mean())
        out[f"real_{label}"] = float(real[mask].mean())
    if min(out.values()) <= 0:
        raise ValueError("a yearly mean is not positive, so the log change is undefined")
    out["log_change_nominal"] = float(np.log(out["nominal_last"] / out["nominal_first"]))
    out["log_change_real"] = float(np.log(out["real_last"] / out["real_first"]))
    out["log_change_price_level"] = out["log_change_nominal"] - out["log_change_real"]
    return out


def ramp(n: int, last_old: int, length: int) -> np.ndarray:
    """Zero up to position `last_old`, one from `last_old + length`, a straight line between."""
    if length < 1:
        raise ValueError("the length of a ramp is at least one month")
    return np.clip((np.arange(n) - last_old) / length, 0.0, 1.0)


def _month_dummies(index: pd.PeriodIndex) -> np.ndarray:
    """A constant and eleven month of year dummies (January is the base)."""
    columns = [np.ones(len(index))] + [(index.month == m).astype(float) for m in range(2, 13)]
    return np.column_stack(columns)


def fit_ramp(series: pd.Series, max_length: int, margin: int = 12) -> tuple[dict[str, object], pd.DataFrame]:
    """Least squares fit of a single move between two levels, by grid search.

    The model is  y_t = month of year means + size * ramp_t(start, length) + e_t.
    Every starting month and every length from 1 to `max_length` is tried, keeping
    at least `margin` months at the old level and `margin` at the new one.

    Returns the best fit and a table with one row per length (the best start for
    that length and its sum of squared residuals as a ratio to the smallest one).
    In the best fit `last_old_month` is the last month at the old level and
    `first_new_month` the first month at the new level; `r2_gain` is the share of
    the variation left after the month of year means that the move accounts for.
    """
    expected = pd.period_range(series.index.min(), series.index.max(), freq="M")
    if not series.index.equals(expected):
        raise ValueError("the series is not one row per calendar month")
    if series.isna().any():
        raise ValueError("the series has missing months")
    n = len(series)
    if max_length < 1 or n < 2 * margin + 2:
        raise ValueError("the series is too short for the margin")
    y = series.to_numpy(dtype=float)
    seasonal = _month_dummies(series.index)
    # Remove the month of year means from y once; each ramp is then cleaned of
    # them and fitted alone (Frisch, Waugh and Lovell), which gives the same
    # size and residuals as the full regression.
    project = seasonal @ np.linalg.pinv(seasonal)
    y_clean = y - project @ y
    ssr_seasonal = float(y_clean @ y_clean)

    rows = []
    for length in range(1, max_length + 1):
        best = None
        for last_old in range(margin - 1, n - margin - length):
            g = ramp(n, last_old, length)
            g_clean = g - project @ g
            denominator = float(g_clean @ g_clean)
            if denominator <= 1e-12:
                continue
            size = float(g_clean @ y_clean) / denominator
            ssr = ssr_seasonal - size * size * denominator
            if best is None or ssr < best["ssr"]:
                best = {"length": length, "last_old": last_old, "size": size, "ssr": ssr}
        if best is not None:
            rows.append(best)
    if not rows:
        raise ValueError("no ramp fits inside the margins")
    table = pd.DataFrame(rows)
    smallest = float(table["ssr"].min())
    table["ssr_ratio"] = table["ssr"] / smallest if smallest > 0 else 1.0
    table["last_old_month"] = [str(series.index[i]) for i in table["last_old"]]
    table["first_new_month"] = [str(series.index[i + k]) for i, k in zip(table["last_old"], table["length"])]
    winner = table.loc[table["ssr"].idxmin()]
    best_fit = {
        "length": int(winner["length"]),
        "last_old_month": winner["last_old_month"],
        "first_new_month": winner["first_new_month"],
        "size": float(winner["size"]),
        "ssr": float(winner["ssr"]),
        "ssr_step_ratio": float(table.loc[table["length"] == 1, "ssr_ratio"].iloc[0]),
        "r2_gain": float(1 - winner["ssr"] / ssr_seasonal) if ssr_seasonal > 0 else 0.0,
        "r2_gain_step": float(1 - table.loc[table["length"] == 1, "ssr"].iloc[0] / ssr_seasonal)
        if ssr_seasonal > 0
        else 0.0,
    }
    return best_fit, table[["length", "last_old_month", "first_new_month", "size", "ssr", "ssr_ratio"]]


def largest_monthly_moves(series: pd.Series, top: int = 5) -> pd.DataFrame:
    """The `top` largest one month changes by absolute size, with each change stated
    in units of the standard deviation of all one month changes in the series."""
    change = series.diff().dropna()
    scale = float(change.std(ddof=1))
    order = change.abs().sort_values(ascending=False).index[:top]
    return pd.DataFrame(
        {"month": [str(m) for m in order], "change": change.loc[order].to_numpy(), "in_sd": change.loc[order].to_numpy() / scale}
    )


def decimal_places(values: pd.Series) -> pd.Series:
    """Number of digits after the decimal point in each value as printed in a file.

    The values have to be read as text (`dtype=str`), since a number loses the
    way it was printed. '33.7' gives 1, '25.0288' gives 4 and '120' gives 0.
    """
    text = values.astype(str).str.strip()
    if not text.str.fullmatch(r"-?\d+(\.\d+)?").all():
        raise ValueError("a value is not a plain decimal number")
    return text.str.partition(".")[2].str.len().astype(int)


def first_month_with_more_decimals(months: pd.PeriodIndex, places: pd.Series, limit: int = 1) -> pd.Period | None:
    """The first month in which a value is printed with more than `limit` decimals."""
    later = pd.Series(places.to_numpy() > limit, index=months).sort_index()
    return later.index[later.to_numpy()][0] if later.any() else None


def change_at_month(panel: pd.DataFrame, month: str, first: str, last: str) -> pd.DataFrame:
    """Set the one month log change of each column in `month` against all the one
    month log changes from `first` to `last`.

    Returns one row per column: the log change in `month`, the same in units of
    the standard deviation of the reference changes, and its rank by absolute
    size among them (1 is the largest; the month itself counts if it is inside
    the reference months).
    """
    if (panel <= 0).any().any():
        raise ValueError("log changes need positive values")
    changes = np.log(panel).diff().dropna()
    target = pd.Period(month, freq="M")
    if target not in changes.index:
        raise ValueError(f"no one month change for {month}")
    reference = changes.loc[first:last]
    if len(reference) < 24:
        raise ValueError("fewer than 24 reference months")
    rows = []
    for column in panel.columns:
        value = float(changes.loc[target, column])
        others = reference[column].drop(target, errors="ignore")
        rows.append(
            {
                "series": column,
                "log_change": value,
                "in_sd": value / float(reference[column].std(ddof=1)),
                "rank": int((others.abs() > abs(value)).sum()) + 1,
                "reference_months": int(len(reference)),
            }
        )
    return pd.DataFrame(rows)
