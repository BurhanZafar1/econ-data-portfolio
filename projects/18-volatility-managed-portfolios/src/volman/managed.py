"""Volatility managed portfolios as in Moreira and Muir (2017, Journal of Finance).

The managed return in month t is (c / RV[t-1]) * f[t], where f is a factor's monthly
excess return, RV[t-1] is the realized variance of its daily returns in the month
before, and c is a constant chosen so that the managed series has the same standard
deviation as f over the sample. Everything the weight uses is known at the end of
month t-1.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm


def realized_variance(daily: pd.Series, min_days: int = 10, average: bool = False) -> pd.Series:
    """Sum of squared deviations of daily returns from their mean, month by month.

    The index of the result is the month end. A month with fewer than `min_days`
    daily returns is set to missing, since a variance from a few days is mostly noise.
    With `average=True` the sum is divided by the number of days in the month, which
    matters only because months differ in their number of trading days.
    """
    daily = daily.dropna()
    groups = daily.groupby(daily.index.to_period("M"))
    rv = groups.apply(lambda x: float(((x - x.mean()) ** 2).sum()))
    if average:
        rv = rv / groups.size()
    rv[groups.size() < min_days] = np.nan
    rv.index = rv.index.to_timestamp("M").normalize()
    rv.name = "rv"
    return rv


def managed_returns(monthly: pd.Series, rv: pd.Series, start=None, end=None, c=None) -> pd.DataFrame:
    """Original and volatility managed monthly returns over [start, end].

    Returns a frame with columns `f` (the original factor), `weight` (c / RV of the
    month before) and `managed`. With `c=None` the constant c is set on the returned
    sample so that the two series have the same standard deviation. A value passed
    as `c` is used as it is, which is how a constant set on one period is carried
    to a later one; the two standard deviations then differ. The constant used is
    in `attrs["c"]`.
    """
    lagged = rv.shift(1).reindex(monthly.index)
    frame = pd.DataFrame({"f": monthly, "rv_lag": lagged}).dropna()
    frame = frame.loc[start:end]
    if (frame["rv_lag"] <= 0).any():
        raise ValueError("realized variance must be positive")
    raw = frame["f"] / frame["rv_lag"]
    if c is None:
        c = frame["f"].std(ddof=1) / raw.std(ddof=1)
    elif not c > 0:
        raise ValueError("c must be positive")
    out = pd.DataFrame({"f": frame["f"], "weight": c / frame["rv_lag"], "managed": c * raw})
    out.attrs["c"] = float(c)
    return out


def alpha_regression(managed: pd.Series, original: pd.Series, annualize: float = 12.0) -> dict:
    """Regress the managed return on the original factor with a constant.

    Returns are multiplied by `annualize` first, as in the paper, so the alpha and
    the root mean squared error are in percent a year when the inputs are monthly
    percent returns. Standard errors are heteroskedasticity robust (HC1).
    """
    y = managed * annualize
    x = sm.add_constant((original * annualize).rename("f"))
    fit = sm.OLS(y, x).fit(cov_type="HC1")
    resid = fit.resid
    return {
        "alpha": float(fit.params["const"]),
        "alpha_se": float(fit.bse["const"]),
        "beta": float(fit.params["f"]),
        "n": int(fit.nobs),
        "r2": float(fit.rsquared),
        "rmse": float(np.sqrt((resid**2).sum() / fit.df_resid)),
    }


def sharpe_ratio(monthly: pd.Series) -> float:
    """Annualized Sharpe ratio of a monthly excess return series."""
    return float(np.sqrt(12.0) * monthly.mean() / monthly.std(ddof=1))
