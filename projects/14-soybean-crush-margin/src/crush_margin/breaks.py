"""Test for one break in the level of a series when the break date is not known.

The test is the sup F test (Quandt 1960; Andrews 1993). For every candidate
break month the regression

    y_t = a + d * 1(t >= break) + controls_t' c + e_t

is compared with the same regression without the step, and F is the usual
F statistic for d = 0. The test statistic is the largest F over all candidate
months and the estimated break month is the month where it occurs. Because the
largest of many F statistics is used, the ordinary F table does not apply.

Two sets of reference values are provided:

* ANDREWS_CRITICAL_VALUES, the large sample values for one restriction and
  15 percent trimming (Andrews 2003, "Tests for parameter instability and
  structural change with unknown change point: a corrigendum", Econometrica
  71(1), Table 1). asymptotic_critical_values() reproduces them by simulation.
* bootstrap_sup_f(), which simulates the series from an AR(1) fitted without a
  break and recomputes the statistic. The wild scheme keeps the size of each
  month's shock and flips its sign at random, so a change in volatility in the
  data is carried into the simulated series.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

# One restriction, trimming 0.15 at each end (Andrews 2003, Table 1).
ANDREWS_CRITICAL_VALUES = {0.10: 7.12, 0.05: 8.68, 0.01: 12.16}
DEFAULT_TRIM = 0.15


def candidate_positions(n_obs: int, trim: float = DEFAULT_TRIM) -> np.ndarray:
    """Positions where the second regime may start.

    Position k means observations 0 to k-1 are before the break and k to
    n_obs-1 are after. At least ceil(trim * n_obs) observations are kept on
    each side.
    """
    if not 0 < trim < 0.5:
        raise ValueError("trim must be between 0 and 0.5")
    edge = math.ceil(trim * n_obs)
    if edge < 2 or n_obs - 2 * edge < 0:
        raise ValueError("the series is too short for this trimming")
    return np.arange(edge, n_obs - edge + 1)


def _f_path(y: np.ndarray, x: np.ndarray, positions: np.ndarray) -> np.ndarray:
    """F statistic for adding a step at each position to the regression of y on x."""
    n, p = x.shape
    q, _ = np.linalg.qr(x)
    y_res = y - q @ (q.T @ y)
    steps = (np.arange(n)[:, None] >= positions[None, :]).astype(float)
    steps_res = steps - q @ (q.T @ steps)
    ssr0 = y_res @ y_res
    explained = (steps_res.T @ y_res) ** 2 / (steps_res**2).sum(axis=0)
    ssr1 = ssr0 - explained
    return explained / (ssr1 / (n - p - 1))


def _design(y: np.ndarray, ar_lags: int) -> tuple[np.ndarray, np.ndarray]:
    """Dependent variable and regressors (constant plus ar_lags lags of y)."""
    if ar_lags < 0:
        raise ValueError("ar_lags must be zero or more")
    target = y[ar_lags:]
    columns = [np.ones(len(target))] + [y[ar_lags - j : len(y) - j] for j in range(1, ar_lags + 1)]
    return target, np.column_stack(columns)


def sup_f_break(series: pd.Series, ar_lags: int = 1, trim: float = DEFAULT_TRIM) -> dict:
    """Sup F test for one break in the level of a series at an unknown date.

    ar_lags = 0 tests a step in the mean. ar_lags = 1 tests a step in the
    intercept of an AR(1), which allows for the series being persistent; the
    lag coefficient is the same before and after the break.

    Returns the statistic, the estimated first month of the new regime, the
    step coefficient d at that month, the implied levels before and after the
    break (intercept divided by one minus the sum of lag coefficients), and
    the whole path of F statistics as a Series indexed by candidate month.
    """
    y = series.to_numpy(dtype=float)
    if np.isnan(y).any():
        raise ValueError("the series has missing values")
    target, x = _design(y, ar_lags)
    index = series.index[ar_lags:]
    positions = candidate_positions(len(target), trim)
    f = _f_path(target, x, positions)
    best = int(np.argmax(f))
    k = int(positions[best])

    step = (np.arange(len(target)) >= k).astype(float)
    coef, *_ = np.linalg.lstsq(np.column_stack([x, step]), target, rcond=None)
    persistence = float(coef[1 : 1 + ar_lags].sum())
    scale = 1 - persistence
    return {
        "sup_f": float(f[best]),
        "break_month": index[k],
        "step": float(coef[-1]),
        "persistence": persistence,
        "level_before": float(coef[0] / scale) if scale > 0 else float("nan"),
        "level_after": float((coef[0] + coef[-1]) / scale) if scale > 0 else float("nan"),
        "n_obs": int(len(target)),
        "first_candidate": index[positions[0]],
        "last_candidate": index[positions[-1]],
        "f_path": pd.Series(f, index=index[positions], name="f"),
    }


def _fit_ar1(y: np.ndarray, step_from: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Least squares AR(1), optionally with a step in the intercept from step_from.

    step_from is a position in y[1:], the same convention as sup_f_break with
    ar_lags = 1. Returns (coefficients, residuals); the coefficients are
    intercept, lag coefficient and, if requested, the step.
    """
    target, x = _design(y, 1)
    if step_from is not None:
        x = np.column_stack([x, (np.arange(len(target)) >= step_from).astype(float)])
    coef, *_ = np.linalg.lstsq(x, target, rcond=None)
    return coef, target - x @ coef


def _simulate(y0: float, coef: np.ndarray, shocks: np.ndarray, step_from: int | None) -> np.ndarray:
    """One path of length len(shocks) + 1 that starts at y0."""
    path = np.empty(len(shocks) + 1)
    path[0] = y0
    for t, shock in enumerate(shocks):
        intercept = coef[0] + (coef[2] if step_from is not None and t >= step_from else 0.0)
        path[t + 1] = intercept + coef[1] * path[t] + shock
    return path


def _shocks(resid: np.ndarray, scheme: str, rng: np.random.Generator) -> np.ndarray:
    if scheme == "wild":
        return resid * rng.choice([-1.0, 1.0], size=len(resid))
    if scheme == "iid":
        return rng.choice(resid - resid.mean(), size=len(resid), replace=True)
    raise ValueError("scheme must be 'wild' or 'iid'")


def bootstrap_sup_f(
    series: pd.Series,
    ar_lags: int = 1,
    trim: float = DEFAULT_TRIM,
    reps: int = 999,
    scheme: str = "wild",
    seed: int = 0,
) -> dict:
    """Bootstrap p value of the sup F statistic under "AR(1), no break".

    The series is simulated reps times from an AR(1) estimated without a break,
    starting at the first observed value, and the sup F statistic with the
    given ar_lags is recomputed on each simulated series. The p value is
    (1 + number of simulated statistics at least as large as the observed one)
    / (1 + reps). ar_lags = 0 is allowed: the statistic is then the step in
    the mean, judged against series that are persistent but have no break.
    """
    y = series.to_numpy(dtype=float)
    observed = sup_f_break(series, ar_lags, trim)["sup_f"]
    coef, resid = _fit_ar1(y)
    rng = np.random.default_rng(seed)
    positions = candidate_positions(len(y) - ar_lags, trim)
    simulated = np.empty(reps)
    for r in range(reps):
        path = _simulate(y[0], coef, _shocks(resid, scheme, rng), None)
        target, x = _design(path, ar_lags)
        simulated[r] = _f_path(target, x, positions).max()
    return {
        "sup_f": observed,
        "p_value": float((1 + (simulated >= observed).sum()) / (1 + reps)),
        "critical_value_5pct": float(np.quantile(simulated, 0.95)),
        "reps": int(reps),
        "scheme": scheme,
    }


def bootstrap_break_month(
    series: pd.Series,
    trim: float = DEFAULT_TRIM,
    reps: int = 999,
    scheme: str = "wild",
    seed: int = 0,
    coverage: float = 0.90,
) -> dict:
    """How precisely the break month is estimated, if there is one break.

    The series is simulated reps times from the AR(1) with a step at the
    estimated break month, and the break month is estimated again on each
    simulated series. Returns the central `coverage` range of those months and
    the share that fall within 12 months of the original estimate. The range
    is conditional on the model: one break, in the intercept only, at a month
    inside the trimmed window.
    """
    y = series.to_numpy(dtype=float)
    index = series.index[1:]
    positions = candidate_positions(len(y) - 1, trim)
    k = int(index.get_loc(sup_f_break(series, 1, trim)["break_month"]))
    coef, resid = _fit_ar1(y, step_from=k)
    rng = np.random.default_rng(seed)
    found = np.empty(reps, dtype=int)
    for r in range(reps):
        path = _simulate(y[0], coef, _shocks(resid, scheme, rng), k)
        target, x = _design(path, 1)
        found[r] = positions[np.argmax(_f_path(target, x, positions))]
    tail = (1 - coverage) / 2
    low, high = np.quantile(found, [tail, 1 - tail], method="nearest")
    return {
        "break_month": index[k],
        "range_low": index[int(low)],
        "range_high": index[int(high)],
        "coverage": coverage,
        "share_within_12_months": float((np.abs(found - k) <= 12).mean()),
        "share_at_last_candidate": float((found == positions[-1]).mean()),
        "reps": int(reps),
        "scheme": scheme,
    }


def asymptotic_critical_values(
    trim: float = DEFAULT_TRIM,
    levels: tuple[float, ...] = (0.10, 0.05, 0.01),
    reps: int = 20000,
    steps: int = 2000,
    seed: int = 0,
) -> dict[float, float]:
    """Large sample critical values of the sup F statistic for one restriction.

    In large samples the statistic behaves like the largest value of
    B(s)^2 / (s (1 - s)) for s between trim and 1 - trim, where B is a Brownian
    bridge (Andrews 1993). This simulates B on a grid of `steps` points. A
    finite grid misses the exact maximum, so the values come out slightly
    below the published ones.
    """
    rng = np.random.default_rng(seed)
    s = np.arange(1, steps + 1) / steps
    keep = (s >= trim) & (s <= 1 - trim)
    weight = s[keep] * (1 - s[keep])
    sups = np.empty(reps)
    for start in range(0, reps, 500):
        size = min(500, reps - start)
        walk = rng.standard_normal((size, steps)).cumsum(axis=1) / math.sqrt(steps)
        bridge = walk - walk[:, [-1]] * s
        sups[start : start + size] = (bridge[:, keep] ** 2 / weight).max(axis=1)
    return {level: float(np.quantile(sups, 1 - level)) for level in levels}
