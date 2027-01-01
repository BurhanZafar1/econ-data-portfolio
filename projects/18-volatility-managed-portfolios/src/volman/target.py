"""Sizing the position by a target in place of the constant c.

Moreira and Muir (2017) choose c so that the managed factor has the same standard
deviation as the original over the whole sample, and say in a footnote that c has no
effect on the Sharpe ratio. Cederburg, O'Doherty, Wang and Yan (2020, section 2.2)
point out that this constant is not known to an investor in real time. Steps 40 and 42
of this project set c from earlier months only, and found that the positions it gives
after 2015 are small.

This module sizes the position another way. The weight for month t is

    (target / RV[t-1]) ** power

where RV[t-1] is last month's realized variance and the target is the variance of
the factor's own monthly returns over the months before the current year. With
power 1 this is a variance target: the weight is one when last month was as volatile
as the factor's history, and c is simply replaced by the historical variance. With
power 0.5 it is a volatility target: the weight is the historical standard deviation
over last month's realized volatility, the variant Moreira and Muir use as a
robustness check because its weights are less extreme.

Neither target uses anything from the current year or later.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .managed import managed_returns


def yearly_target(monthly: pd.Series, years, min_months: int = 120, window: int | None = None) -> pd.Series:
    """The variance of the factor's monthly returns known at the start of each year in `years`.

    The value for year Y is the sample variance of the monthly returns up to December
    of year Y-1, all of them or the last `window`. A year with fewer than `min_months`
    earlier months raises an error.
    """
    if window is not None and window < min_months:
        raise ValueError("window is shorter than min_months")
    monthly = monthly.dropna()
    values = {}
    for year in years:
        past = monthly.loc[: pd.Timestamp(year=int(year) - 1, month=12, day=31)]
        if len(past) < min_months:
            raise ValueError(f"only {len(past)} months before {year}, fewer than {min_months}")
        if window is not None:
            past = past.iloc[-window:]
        values[int(year)] = float(past.var(ddof=1))
    return pd.Series(values, name="target")


def managed_returns_target(
    monthly: pd.Series,
    rv: pd.Series,
    start,
    end=None,
    power: float = 1.0,
    min_months: int = 120,
    window: int | None = None,
    cap: float | None = None,
) -> pd.DataFrame:
    """Managed returns over [start, end] with the weight (target / RV of the month before) ** power.

    Returns the columns of `managed_returns` plus `target`, the historical variance
    in force in each month. `power` is 1 for a variance target and 0.5 for a
    volatility target. With `cap`, the weight is limited to that number.
    """
    if power not in (0.5, 1.0):
        raise ValueError("power must be 1 (variance target) or 0.5 (volatility target)")
    if cap is not None and not cap > 0:
        raise ValueError("cap must be positive")
    frame = managed_returns(monthly, rv, start=start, end=end, c=1.0)
    if frame.empty:
        raise ValueError("no months in the period")
    by_year = yearly_target(monthly, sorted(set(frame.index.year)), min_months=min_months, window=window)
    target = pd.Series(by_year.reindex(frame.index.year).to_numpy(), index=frame.index)
    # frame["weight"] is 1 / RV of the month before, since c was passed as 1.
    weight = (target * frame["weight"]) ** power
    if cap is not None:
        weight = weight.clip(upper=cap)
    return pd.DataFrame({"f": frame["f"], "weight": weight, "managed": weight * frame["f"], "target": target})


def variance_ratio(monthly: pd.Series, rv: pd.Series, start=None, end=None) -> float:
    """Variance of the monthly returns over the mean realized variance of the same months.

    The realized variance adds up squared daily returns. If daily returns were
    uncorrelated from day to day the two would agree on average and the ratio would
    be near one. Positive correlation between days makes monthly returns more
    variable than the daily ones suggest and the ratio exceeds one; negative
    correlation does the opposite. A variance target inherits this ratio: the
    historical variance is measured on monthly returns and the signal on daily ones.
    """
    frame = pd.DataFrame({"f": monthly, "rv": rv.reindex(monthly.index)}).dropna().loc[start:end]
    return float(frame["f"].var(ddof=1) / frame["rv"].mean())
