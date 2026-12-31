"""Out of sample check of a volatility managed factor.

The sample is cut at a date. The constant c is set on the months up to the cut and
carried unchanged to the months after it, so nothing about the later months is used
to build the later managed returns. The regression of the managed return on the
original factor is then run on each part separately.

Two things make the two alphas hard to compare directly:

1. The alpha in percent depends on the size of the position. If the factor is more
   volatile after the cut than before, a fixed c gives smaller weights and a smaller
   alpha in percent for the same quality of signal. The appraisal ratio (alpha over
   the residual standard deviation, both annual) does not depend on c.
2. The later sample is short. `expected_t` says what t statistic the later sample
   would be expected to give if the earlier appraisal ratio had continued unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .managed import alpha_regression, managed_returns, sharpe_ratio


def appraisal_ratio(fit: dict, annualize: float = 12.0) -> float:
    """Annual alpha over the annual standard deviation of the regression residual.

    `fit` comes from `alpha_regression`, where the returns were multiplied by
    `annualize`. That puts the alpha in percent a year but makes the RMSE
    sqrt(annualize) times the annual residual standard deviation, so the ratio is
    alpha / (rmse / sqrt(annualize)).
    """
    return float(fit["alpha"] / (fit["rmse"] / np.sqrt(annualize)))


def expected_t(t_in: float, n_in: int, n_out: int) -> float:
    """The t statistic expected from n_out months if the effect seen in n_in months continued.

    A t statistic grows with the square root of the number of observations when the
    effect and the noise stay the same, so the expected value is t_in * sqrt(n_out / n_in).
    """
    if n_in <= 0 or n_out <= 0:
        raise ValueError("sample sizes must be positive")
    return float(t_in * np.sqrt(n_out / n_in))


def gap_in_standard_errors(t_in: float, n_in: int, t_out: float, n_out: int) -> float:
    """How far the later t statistic is from the one expected, in standard errors.

    The later t statistic has a standard error of about one. The expected value is
    itself estimated, with a standard error of sqrt(n_out / n_in). The two samples do
    not overlap, so the variances add. A value beyond about 2 in either direction
    says the later sample is hard to square with the earlier effect continuing.
    """
    return float((t_out - expected_t(t_in, n_in, n_out)) / np.sqrt(1.0 + n_out / n_in))


def _summary(series: pd.DataFrame) -> dict:
    fit = alpha_regression(series["managed"], series["f"])
    fit["alpha_t"] = fit["alpha"] / fit["alpha_se"]
    fit["alpha_low"] = fit["alpha"] - 1.96 * fit["alpha_se"]
    fit["alpha_high"] = fit["alpha"] + 1.96 * fit["alpha_se"]
    fit["appraisal"] = appraisal_ratio(fit)
    fit["sharpe_original"] = sharpe_ratio(series["f"])
    fit["sharpe_managed"] = sharpe_ratio(series["managed"])
    fit["sd_original"] = float(series["f"].std(ddof=1))
    fit["sd_managed"] = float(series["managed"].std(ddof=1))
    fit["weight_median"] = float(series["weight"].median())
    fit["weight_max"] = float(series["weight"].max())
    fit["first_month"] = series.index[0].strftime("%Y-%m")
    fit["last_month"] = series.index[-1].strftime("%Y-%m")
    return fit


def split_sample(monthly: pd.Series, rv: pd.Series, cut, end=None) -> dict:
    """In sample and out of sample results for one factor.

    Months up to and including `cut` are the in sample part and set c. Months after
    `cut`, up to `end`, are the out of sample part and use that c. Returns a dict with
    keys `c`, `in` and `out` (each a dict of regression results and descriptive
    numbers), `expected_t` and `gap`.
    """
    cut = pd.Timestamp(cut)
    inside = managed_returns(monthly, rv, end=cut)
    c = inside.attrs["c"]
    outside = managed_returns(monthly, rv, start=cut + pd.Timedelta(days=1), end=end, c=c)
    if outside.empty:
        raise ValueError("no months after the cut")
    a, b = _summary(inside), _summary(outside)
    return {
        "c": c,
        "in": a,
        "out": b,
        "expected_t": expected_t(a["alpha_t"], a["n"], b["n"]),
        "gap": gap_in_standard_errors(a["alpha_t"], a["n"], b["alpha_t"], b["n"]),
    }


def yearly_c(monthly: pd.Series, rv: pd.Series, years, min_months: int = 120, window: int | None = None) -> pd.Series:
    """The constant c an investor could have set at the start of each year in `years`.

    The value for year Y is set on every month up to December of year Y-1, in the
    same way as on a whole sample: the factor's standard deviation over those months
    divided by the standard deviation of the factor return over the lagged realized
    variance. Nothing from year Y or later is used. With `window=None` all earlier
    months are used; with a number, only the last `window` of them, so the constant
    follows the recent level of volatility and forgets the distant past. A year with
    fewer than `min_months` earlier months raises an error, since a standard
    deviation from a short history is not a number anyone would have sized a
    position on.
    """
    if window is not None and window < min_months:
        raise ValueError("window is shorter than min_months")
    values = {}
    for year in years:
        past = managed_returns(monthly, rv, end=pd.Timestamp(year=int(year) - 1, month=12, day=31), c=1.0)
        if len(past) < min_months:
            raise ValueError(f"only {len(past)} months before {year}, fewer than {min_months}")
        if window is not None:
            past = past.iloc[-window:]
        values[int(year)] = float(past["f"].std(ddof=1) / past["managed"].std(ddof=1))
    return pd.Series(values, name="c")


def managed_returns_reset(
    monthly: pd.Series, rv: pd.Series, start, end=None, min_months: int = 120, window: int | None = None
) -> pd.DataFrame:
    """Managed returns over [start, end] with c reset each January from the data before it.

    Returns the same columns as `managed_returns` plus `c`, the constant in force in
    each month. Within a calendar year c is one number, so the weight still moves
    only with last month's realized variance; between years it changes by however
    much the new year of history moves the two standard deviations. `window` is
    passed to `yearly_c`.
    """
    frame = managed_returns(monthly, rv, start=start, end=end, c=1.0)
    if frame.empty:
        raise ValueError("no months in the period")
    c_by_year = yearly_c(monthly, rv, sorted(set(frame.index.year)), min_months=min_months, window=window)
    c = pd.Series(c_by_year.reindex(frame.index.year).to_numpy(), index=frame.index)
    out = pd.DataFrame({"f": frame["f"], "weight": c * frame["weight"], "managed": c * frame["managed"], "c": c})
    return out


def reset_sample(monthly: pd.Series, rv: pd.Series, cut, end=None, window: int | None = None) -> dict:
    """The months after `cut` under two rules for c: fixed at the cut, and reset each January.

    The reset uses all earlier months, or the last `window` of them. Returns a dict
    with keys `fixed` and `reset` (each a dict as in `split_sample`), `c_fixed`,
    `c_first` and `c_last` (the reset constant in the first and the last year) and
    `in` (the months up to the cut, which both rules share).
    """
    cut = pd.Timestamp(cut)
    base = split_sample(monthly, rv, cut, end=end)
    series = managed_returns_reset(monthly, rv, start=cut + pd.Timedelta(days=1), end=end, window=window)
    return {
        "in": base["in"],
        "fixed": base["out"],
        "reset": _summary(series),
        "c_fixed": base["c"],
        "c_first": float(series["c"].iloc[0]),
        "c_last": float(series["c"].iloc[-1]),
    }
