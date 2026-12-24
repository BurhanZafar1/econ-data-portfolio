"""Probabilistic and deflated Sharpe ratios.

Sources
-------
Bailey, D. H., and Lopez de Prado, M. (2012). The Sharpe Ratio Efficient Frontier.
    Journal of Risk 15(2), 3 to 44. Probabilistic Sharpe ratio and minimum track record length.
Bailey, D. H., and Lopez de Prado, M. (2014). The Deflated Sharpe Ratio: Correcting for
    Selection Bias, Backtest Overfitting and Non-Normality. Journal of Portfolio Management
    40(5), 94 to 107. https://papers.ssrn.com/abstract=2460551
Mertens, E. (2002). Comments on variance of the IID estimator in Lo (2002). The standard
    error of a Sharpe ratio when returns are skewed or fat tailed.

Units
-----
Every Sharpe ratio that goes into or comes out of these functions is per period (per month
for monthly returns, per day for daily returns), not annualized. The formulas are not
invariant to annualizing: a ratio scaled by sqrt(12) set against a count of months gives a
wrong answer. Kurtosis is raw, so a normal distribution has kurtosis 3.

Limits
------
The standard error assumes returns that are independent over time. Autocorrelated returns
make the true error larger or smaller than the one used here. The expected maximum assumes
trials that are independent of each other with a true Sharpe ratio of zero; when trials are
correlated, the count of trials overstates the number of independent tests and the deflated
ratio is too low.
"""

from __future__ import annotations

import numpy as np
from scipy import stats as st

EULER = 0.5772156649015329


def sharpe_ratio(x: np.ndarray) -> float:
    """Per period Sharpe ratio of excess returns: mean over sample standard deviation."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 1 or len(x) < 2:
        raise ValueError("need a one dimensional series of at least two returns")
    if np.isnan(x).any():
        raise ValueError("returns contain missing values")
    sd = x.std(ddof=1)
    if sd == 0:
        raise ValueError("returns have zero variance")
    return float(x.mean() / sd)


def sharpe_ratio_se(sr: float, n: int, skew: float = 0.0, kurt: float = 3.0) -> float:
    """Standard error of a per period Sharpe ratio from n independent returns (Mertens, 2002).

    With normal returns (skew 0, kurt 3) this is sqrt((1 + sr^2 / 2) / (n - 1)).
    """
    if n < 2:
        raise ValueError("need at least two observations")
    v = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr**2
    if v <= 0:
        raise ValueError("skewness and kurtosis are not consistent with this Sharpe ratio")
    return float(np.sqrt(v / (n - 1.0)))


def probabilistic_sharpe(sr: float, sr_star: float, n: int, skew: float = 0.0, kurt: float = 3.0) -> float:
    """Probability that the true Sharpe ratio is above sr_star, given an estimate sr from n returns."""
    return float(st.norm.cdf((sr - sr_star) / sharpe_ratio_se(sr, n, skew, kurt)))


def min_track_record_length(sr: float, sr_star: float, skew: float = 0.0, kurt: float = 3.0,
                            confidence: float = 0.95) -> float:
    """Number of returns needed for probabilistic_sharpe(sr, sr_star, n) to reach the confidence level.

    Not rounded. Infinite when sr is not above sr_star.
    """
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be strictly between 0 and 1")
    if sr <= sr_star:
        return float("inf")
    v = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr**2
    if v <= 0:
        raise ValueError("skewness and kurtosis are not consistent with this Sharpe ratio")
    return float(1.0 + v * (st.norm.ppf(confidence) / (sr - sr_star)) ** 2)


def expected_max_sharpe(var_sr: float, n_trials: int) -> float:
    """Expected largest of n_trials estimated Sharpe ratios when every true ratio is zero.

    var_sr is the variance of the estimated ratios across trials. The formula is the
    approximation in equation 1 of Bailey and Lopez de Prado (2014) and needs two or more trials.
    """
    if n_trials < 2:
        raise ValueError("the expected maximum needs at least two trials")
    if var_sr < 0:
        raise ValueError("variance cannot be negative")
    z1 = st.norm.ppf(1.0 - 1.0 / n_trials)
    z2 = st.norm.ppf(1.0 - 1.0 / (n_trials * np.e))
    return float(np.sqrt(var_sr) * ((1.0 - EULER) * z1 + EULER * z2))


def deflated_sharpe(x: np.ndarray, trial_srs: np.ndarray, n_trials: int | None = None) -> tuple[float, float]:
    """Deflated Sharpe ratio of the return series x. Returns (DSR, SR0).

    trial_srs holds the per period Sharpe ratio of every variant that was tried, including the
    one in x. SR0 is the ratio the best of that many trials would be expected to show if none
    had any true return. DSR is the probability that the true ratio of x is above SR0.
    n_trials replaces the count of trials when the number of independent trials is thought to
    differ from len(trial_srs); the variance still comes from trial_srs.
    """
    x = np.asarray(x, dtype=float)
    trial_srs = np.asarray(trial_srs, dtype=float)
    if len(trial_srs) < 2:
        raise ValueError("need the Sharpe ratios of at least two trials")
    n_trials = len(trial_srs) if n_trials is None else n_trials
    sr0 = expected_max_sharpe(float(np.var(trial_srs, ddof=1)), n_trials)
    dsr = probabilistic_sharpe(sharpe_ratio(x), sr0, len(x), float(st.skew(x)),
                               float(st.kurtosis(x, fisher=False)))
    return dsr, sr0
