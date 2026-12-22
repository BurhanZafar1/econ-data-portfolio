"""Market model and abnormal returns for one security and one event.

The market model is the regression of a security's return on the market return
over an estimation window that ends before the event:

    r_t = alpha + beta * m_t + e_t,    t in the estimation window, T days.

The abnormal return on an event window day is what the model did not predict,

    AR_t = r_t - alpha_hat - beta_hat * m_t,

and the cumulative abnormal return (CAR) is the sum of AR_t over the event window.

alpha_hat and beta_hat are estimates, so the abnormal returns carry their
sampling error as well as the day's own noise. With normal, independent errors
of variance sigma^2 the L abnormal returns of the event window have covariance

    V = sigma^2 * (I + X* (X'X)^-1 X*'),

where X is the T by 2 matrix of ones and market returns in the estimation window
and X* the same L by 2 matrix in the event window (Campbell, Lo and MacKinlay,
1997, The Econometrics of Financial Markets, section 4.4, equation 4.4.9). For
the market model this has a closed form with no matrix inverse:

    V[s, t] = sigma^2 * (1{s = t} + 1/T + (m_s - mbar)(m_t - mbar) / S),

with mbar the mean and S the sum of squared deviations of the market return in
the estimation window. The variance of the CAR is the sum of every element of V.
It is larger than L * sigma^2, and the off diagonal terms make the shortfall of
the simple formula grow with the square of the window length. With sigma^2
replaced by its unbiased estimate, CAR / sd(CAR) has a Student t distribution
with T - 2 degrees of freedom when there is no event effect.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class MarketModel:
    """Fitted market model and what is needed to predict outside the estimation window."""

    alpha: float
    beta: float
    sigma2: float  # residual variance with T - 2 degrees of freedom
    nobs: int  # T, days in the estimation window
    market_mean: float  # mbar
    market_ssd: float  # S, sum of squared deviations of the market return

    @property
    def dof(self) -> int:
        return self.nobs - 2


@dataclass(frozen=True)
class CarResult:
    """Cumulative abnormal return of one event with its test against zero."""

    car: float
    variance: float
    t_stat: float
    dof: int
    p_value: float  # two sided

    @property
    def scar(self) -> float:
        """Standardized CAR, the CAR divided by its standard deviation."""
        return self.t_stat


def _as_pair(stock, market) -> tuple[np.ndarray, np.ndarray]:
    stock = np.asarray(stock, dtype=float)
    market = np.asarray(market, dtype=float)
    if stock.ndim != 1 or market.ndim != 1:
        raise ValueError("returns must be one dimensional")
    if stock.shape != market.shape:
        raise ValueError("stock and market returns must have the same length")
    if not (np.isfinite(stock).all() and np.isfinite(market).all()):
        raise ValueError("returns contain missing or infinite values")
    return stock, market


def fit_market_model(stock, market) -> MarketModel:
    """Ordinary least squares of the stock return on the market return."""
    stock, market = _as_pair(stock, market)
    nobs = stock.size
    if nobs < 3:
        raise ValueError("the estimation window needs at least 3 days")
    market_mean = market.mean()
    deviation = market - market_mean
    market_ssd = float(deviation @ deviation)
    if np.ptp(market) == 0.0:
        raise ValueError("the market return does not vary in the estimation window")
    beta = float(deviation @ (stock - stock.mean())) / market_ssd
    alpha = float(stock.mean() - beta * market_mean)
    residual = stock - alpha - beta * market
    sigma2 = float(residual @ residual) / (nobs - 2)
    return MarketModel(alpha, beta, sigma2, nobs, float(market_mean), market_ssd)


def abnormal_returns(model: MarketModel, stock, market) -> np.ndarray:
    """Return less the market model prediction, day by day."""
    stock, market = _as_pair(stock, market)
    return stock - model.alpha - model.beta * market


def abnormal_return_covariance(model: MarketModel, market) -> np.ndarray:
    """Covariance matrix of the abnormal returns on the days whose market returns are given.

    Includes the sampling error of alpha_hat and beta_hat (see the module docstring).
    """
    market = np.asarray(market, dtype=float)
    if market.ndim != 1 or market.size == 0:
        raise ValueError("market returns must be a non empty one dimensional array")
    deviation = market - model.market_mean
    estimation_error = 1.0 / model.nobs + np.outer(deviation, deviation) / model.market_ssd
    return model.sigma2 * (np.eye(market.size) + estimation_error)


def car_variance(model: MarketModel, market, *, estimation_error: bool = True) -> float:
    """Variance of the cumulative abnormal return over the days given.

    With ``estimation_error=False`` it returns L * sigma^2, the textbook shortcut
    that treats alpha and beta as known. It is kept so the two can be compared.
    """
    market = np.asarray(market, dtype=float)
    if market.ndim != 1 or market.size == 0:
        raise ValueError("market returns must be a non empty one dimensional array")
    length = market.size
    if not estimation_error:
        return model.sigma2 * length
    deviation_sum = float((market - model.market_mean).sum())
    return model.sigma2 * (length + length**2 / model.nobs + deviation_sum**2 / model.market_ssd)


def cumulative_abnormal_return(
    model: MarketModel, stock, market, *, estimation_error: bool = True
) -> CarResult:
    """CAR over the event window days given, with a t test against zero."""
    car = float(abnormal_returns(model, stock, market).sum())
    variance = car_variance(model, market, estimation_error=estimation_error)
    if variance <= 0.0:
        raise ValueError("the market model fits exactly, so the CAR has no standard error")
    t_stat = car / np.sqrt(variance)
    p_value = float(2.0 * stats.t.sf(abs(t_stat), model.dof))
    return CarResult(car, variance, float(t_stat), model.dof, p_value)


def event_windows(
    n_days: int, event_day: int, *, estimation_days: int, gap: int, pre: int, post: int
) -> tuple[slice, slice]:
    """Slices for the estimation window and the event window around ``event_day``.

    The event window runs from ``pre`` days before the event day to ``post`` days
    after it. The estimation window is the ``estimation_days`` days that end
    ``gap`` days before the event window starts, so the two never overlap.
    """
    if min(estimation_days, gap, pre, post) < 0:
        raise ValueError("window lengths cannot be negative")
    if estimation_days < 3:
        raise ValueError("the estimation window needs at least 3 days")
    if not 0 <= event_day < n_days:
        raise ValueError("the event day is outside the data")
    event_start = event_day - pre
    event_stop = event_day + post + 1
    estimation_stop = event_start - gap
    estimation_start = estimation_stop - estimation_days
    if estimation_start < 0:
        raise ValueError("not enough days before the event for the estimation window")
    if event_stop > n_days:
        raise ValueError("not enough days after the event for the event window")
    return slice(estimation_start, estimation_stop), slice(event_start, event_stop)


def event_car(
    stock,
    market,
    event_day: int,
    *,
    estimation_days: int = 120,
    gap: int = 10,
    pre: int = 1,
    post: int = 1,
    estimation_error: bool = True,
) -> CarResult:
    """Fit the market model before the event and test the CAR around it."""
    stock, market = _as_pair(stock, market)
    estimation, event = event_windows(
        stock.size, event_day, estimation_days=estimation_days, gap=gap, pre=pre, post=post
    )
    model = fit_market_model(stock[estimation], market[estimation])
    return cumulative_abnormal_return(
        model, stock[event], market[event], estimation_error=estimation_error
    )
