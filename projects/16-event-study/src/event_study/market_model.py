"""Market model, abnormal returns and cumulative abnormal returns for one event.

The market model is R_t = alpha + beta * Rm_t + e_t, fitted by least squares on an
estimation window that ends before the event. The abnormal return on an event day is
the return less what the fitted line predicts from the market return that day.

The variance of a cumulative abnormal return has two parts: the variance of the
residuals themselves, and the error in the estimated alpha and beta, which is shared
by every day of the event window and so does not average out. See Campbell, Lo and
MacKinlay (1997), The Econometrics of Financial Markets, section 4.4.
"""

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class MarketModel:
    alpha: float
    beta: float
    sigma: float  # residual standard deviation, n - 2 degrees of freedom
    n: int  # days in the estimation window
    market_mean: float  # mean market return in the estimation window
    market_ss: float  # sum of squared deviations of the market return from that mean

    @property
    def dof(self) -> int:
        return self.n - 2


@dataclass(frozen=True)
class EventResult:
    car: float
    se: float
    t: float
    p: float  # two sided, Student t with n - 2 degrees of freedom
    scar: float  # car / se, the standardized cumulative abnormal return
    dof: int


def _as_pair(stock, market):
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
    """Least squares fit of stock returns on market returns over the estimation window."""
    stock, market = _as_pair(stock, market)
    n = stock.size
    if n < 3:
        raise ValueError("the estimation window needs at least 3 days")
    if np.ptp(market) == 0.0:
        raise ValueError("the market return does not vary in the estimation window")
    market_mean = market.mean()
    dm = market - market_mean
    market_ss = float(dm @ dm)
    beta = float(dm @ (stock - stock.mean())) / market_ss
    alpha = float(stock.mean() - beta * market_mean)
    resid = stock - alpha - beta * market
    sigma = float(np.sqrt(resid @ resid / (n - 2)))
    return MarketModel(alpha, beta, sigma, n, float(market_mean), market_ss)


def abnormal_returns(stock, market, model: MarketModel) -> np.ndarray:
    """Return less the market model prediction, day by day."""
    stock, market = _as_pair(stock, market)
    return stock - model.alpha - model.beta * market


def car_variance(market, model: MarketModel) -> float:
    """Variance of the abnormal return summed over the event window.

    sigma^2 * [L + L^2 / n + (sum of (Rm_t - market_mean))^2 / market_ss]

    L is the number of event days. The first term is the residual variance. The other
    two are the error in alpha and in beta. With L = 1 this is the usual variance of a
    least squares prediction error.
    """
    market = np.asarray(market, dtype=float)
    length = market.size
    if length == 0:
        raise ValueError("the event window is empty")
    shift = float((market - model.market_mean).sum())
    return model.sigma**2 * (length + length**2 / model.n + shift**2 / model.market_ss)


def event_test(stock, market, model: MarketModel) -> EventResult:
    """Cumulative abnormal return over the event window with its t test."""
    ar = abnormal_returns(stock, market, model)
    car = float(ar.sum())
    se = float(np.sqrt(car_variance(market, model)))
    if se == 0.0:
        raise ValueError("the market model fits exactly, so the test is undefined")
    t = car / se
    p = float(2 * stats.t.sf(abs(t), model.dof))
    return EventResult(car, se, t, p, t, model.dof)


def windows(event_pos: int, n_obs: int, estimation: int = 250, gap: int = 10, pre: int = 1, post: int = 1):
    """Estimation and event window as slices into a return series, by position.

    The event window runs from `pre` days before the event to `post` days after it.
    The estimation window is the `estimation` days that end `gap` days before the event
    window starts, so that leakage ahead of the event does not enter the fit.
    """
    if min(estimation, gap, pre, post) < 0 or estimation < 3:
        raise ValueError("window lengths must be non negative and the estimation window at least 3 days")
    event_start = event_pos - pre
    event_stop = event_pos + post + 1
    est_stop = event_start - gap
    est_start = est_stop - estimation
    if est_start < 0:
        raise ValueError("not enough history before the event for the estimation window")
    if event_stop > n_obs:
        raise ValueError("the event window runs past the end of the series")
    return slice(est_start, est_stop), slice(event_start, event_stop)
