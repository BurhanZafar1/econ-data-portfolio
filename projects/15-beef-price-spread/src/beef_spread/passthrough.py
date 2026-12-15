"""Pass through of the farm value of beef to the retail value.

    d_retail[t] = a + sum_k up[k] * d_farm_plus[t-k] + sum_k down[k] * d_farm_minus[t-k] + e[t]

where d_ is the monthly change in the natural log, d_farm_plus = max(d_farm, 0) and
d_farm_minus = min(d_farm, 0). The sum of the up coefficients is the long run
elasticity of the retail value to a rise in the farm value, and the sum of the down
coefficients the elasticity to a fall. Standard errors are Newey and West (1987).
OLS and the covariance matrix are written out in numpy so every step is visible; a
test checks them against statsmodels. The layout follows project 07 (deposit betas).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass(frozen=True)
class OLSResult:
    names: tuple[str, ...]
    params: np.ndarray
    cov: np.ndarray
    nobs: int
    r_squared: float
    hac_lags: int

    def combination(self, weights: np.ndarray) -> tuple[float, float]:
        """Estimate and standard error of the linear combination weights @ params."""
        return float(weights @ self.params), float(np.sqrt(weights @ self.cov @ weights))


def newey_west_lags(nobs: int) -> int:
    """Rule of thumb bandwidth floor(4 * (T / 100) ** (2 / 9)) from Newey and West (1994)."""
    return int(np.floor(4 * (nobs / 100) ** (2 / 9)))


def ols_hac(y: np.ndarray, x: np.ndarray, names: tuple[str, ...], lags: int | None = None) -> OLSResult:
    """OLS with a Bartlett kernel HAC covariance and the n / (n - k) small sample factor.

    ``x`` must already include a constant column if one is wanted.
    """
    n, k = x.shape
    if n <= k:
        raise ValueError("more regressors than observations")
    lags = newey_west_lags(n) if lags is None else lags
    xtx_inv = np.linalg.inv(x.T @ x)
    params = xtx_inv @ x.T @ y
    resid = y - x @ params
    scores = x * resid[:, None]
    meat = scores.T @ scores
    for lag in range(1, lags + 1):
        weight = 1 - lag / (lags + 1)
        gamma = scores[lag:].T @ scores[:-lag]
        meat += weight * (gamma + gamma.T)
    cov = xtx_inv @ meat @ xtx_inv * n / (n - k)
    r_squared = 1 - (resid @ resid) / np.sum((y - y.mean()) ** 2)
    return OLSResult(names, params, cov, n, float(r_squared), lags)


def log_changes(panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly changes in the natural log of the retail and net farm values."""
    logs = np.log(panel[["retail", "net_farm"]])
    return logs.diff().rename(columns={"retail": "d_retail", "net_farm": "d_farm"})


def lag_design(d_farm: pd.Series, max_lag: int) -> pd.DataFrame:
    """Columns up_0..up_K and down_0..down_K built from the farm value change."""
    plus, minus = d_farm.clip(lower=0), d_farm.clip(upper=0)
    columns = {f"up_{k}": plus.shift(k) for k in range(max_lag + 1)}
    columns.update({f"down_{k}": minus.shift(k) for k in range(max_lag + 1)})
    return pd.DataFrame(columns, index=d_farm.index)


@dataclass(frozen=True)
class PassThrough:
    sample: str
    max_lag: int
    nobs: int
    r_squared: float
    hac_lags: int
    long_run_up: float
    se_up: float
    long_run_down: float
    se_down: float
    asym_diff: float
    asym_se: float
    asym_p: float
    same_month_up: float
    same_month_down: float
    up_lags: tuple[float, ...]
    down_lags: tuple[float, ...]
    fit: OLSResult


def estimate_pass_through(changes: pd.DataFrame, sample_mask: pd.Series, sample: str, max_lag: int) -> PassThrough:
    """Fit the asymmetric distributed lag model on the months where sample_mask is true.

    Lags are built on the whole series first, so a sample that starts in a given
    month still uses the farm value changes of the months before it.
    """
    design = lag_design(changes["d_farm"], max_lag)
    frame = design.assign(y=changes["d_retail"])[sample_mask].dropna()
    regressors = list(design.columns)
    x = np.column_stack([np.ones(len(frame)), frame[regressors].to_numpy()])
    fit = ols_hac(frame["y"].to_numpy(), x, ("const", *regressors))

    n_lag = max_lag + 1
    up_w = np.r_[0.0, np.ones(n_lag), np.zeros(n_lag)]
    down_w = np.r_[0.0, np.zeros(n_lag), np.ones(n_lag)]
    up, se_up = fit.combination(up_w)
    down, se_down = fit.combination(down_w)
    diff, diff_se = fit.combination(up_w - down_w)
    p_value = 2 * stats.t.sf(abs(diff / diff_se), fit.nobs - len(fit.params))
    return PassThrough(
        sample=sample,
        max_lag=max_lag,
        nobs=fit.nobs,
        r_squared=fit.r_squared,
        hac_lags=fit.hac_lags,
        long_run_up=up,
        se_up=se_up,
        long_run_down=down,
        se_down=se_down,
        asym_diff=diff,
        asym_se=diff_se,
        asym_p=float(p_value),
        same_month_up=float(fit.params[1]),
        same_month_down=float(fit.params[1 + n_lag]),
        up_lags=tuple(float(v) for v in fit.params[1 : 1 + n_lag]),
        down_lags=tuple(float(v) for v in fit.params[1 + n_lag :]),
        fit=fit,
    )


def pass_through_table(results: list[PassThrough]) -> pd.DataFrame:
    """Flatten results into a table (lag coefficients dropped for readability)."""
    rows = [{k: v for k, v in vars(r).items() if k not in ("up_lags", "down_lags", "fit")} for r in results]
    return pd.DataFrame(rows)


def cumulative_response(result: PassThrough) -> pd.DataFrame:
    """Response after 0, 1, ..., K months: running sums of the lag coefficients.

    Each row also tests whether the response to a rise equals the response to a
    fall at that horizon (t reference with nobs minus parameters degrees of freedom).
    """
    n_lag = result.max_lag + 1
    dof = result.nobs - len(result.fit.params)
    rows = []
    for h in range(n_lag):
        first = np.r_[np.ones(h + 1), np.zeros(n_lag - h - 1)]
        up_w = np.r_[0.0, first, np.zeros(n_lag)]
        down_w = np.r_[0.0, np.zeros(n_lag), first]
        up, se_up = result.fit.combination(up_w)
        down, se_down = result.fit.combination(down_w)
        diff, diff_se = result.fit.combination(up_w - down_w)
        rows.append(
            {
                "months_after": h,
                "up": up,
                "se_up": se_up,
                "down": down,
                "se_down": se_down,
                "diff": diff,
                "diff_se": diff_se,
                "diff_p": float(2 * stats.t.sf(abs(diff / diff_se), dof)),
            }
        )
    return pd.DataFrame(rows)


def cent_changes(panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly changes in cents per retail pound, for the check in cents."""
    return panel[["retail", "net_farm"]].diff().rename(columns={"retail": "d_retail", "net_farm": "d_farm"})


def cents_pass_through(elasticity: float, farm_share: float) -> float:
    """Cents of retail change per cent of farm value change implied by an elasticity.

    d_retail / d_farm = elasticity * retail / farm = elasticity / farm_share.
    """
    if not 0 < farm_share <= 1:
        raise ValueError("farm_share must be in (0, 1]")
    return elasticity / farm_share
