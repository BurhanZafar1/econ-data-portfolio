"""Simulated returns with a known event effect, for known answer tests.

Nothing here is real data. Market returns are independent normal draws, each
stock follows the market model exactly with independent normal errors, and the
event adds a fixed abnormal return on the event day and can scale the standard
deviation of the error over the event window. Real daily returns have fatter
tails, changing volatility and correlation across stocks, none of which is here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from event_study.market_model import cumulative_abnormal_return, fit_market_model


@dataclass(frozen=True)
class Design:
    """One simulated event study."""

    n_events: int = 50
    estimation_days: int = 120
    pre: int = 1
    post: int = 1
    abnormal_return: float = 0.0  # added to the stock return on the event day
    event_sd_scale: float = 1.0  # error standard deviation in the event window, relative to before
    random_event_scale: bool = False  # if True each event draws its own scale, see simulate_events
    market_mean: float = 0.0004
    market_sd: float = 0.01
    sd_low: float = 0.01  # each stock's error standard deviation is uniform between these
    sd_high: float = 0.03

    @property
    def event_days(self) -> int:
        return self.pre + self.post + 1


def simulate_events(design: Design, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Returns for every event: estimation window then event window, one row per event.

    With ``random_event_scale`` the event window error of each stock is scaled by
    sqrt(1 + (s^2 - 1) * u_i) with u_i exponential with mean 1, so the variance
    rises by the factor s^2 on average but by a different amount for each event.
    That is the case in which an average CAR test built on estimation window
    variances is known to reject too often.
    """
    if design.event_sd_scale < 1.0:
        raise ValueError("event_sd_scale must be 1 or more")
    n, t, length = design.n_events, design.estimation_days, design.event_days
    alpha = rng.normal(0.0, 0.0005, n)
    beta = rng.uniform(0.5, 1.5, n)
    sd = rng.uniform(design.sd_low, design.sd_high, n)
    market = rng.normal(design.market_mean, design.market_sd, (n, t + length))
    error = rng.normal(0.0, 1.0, (n, t + length)) * sd[:, None]
    if design.random_event_scale:
        scale = np.sqrt(1.0 + (design.event_sd_scale**2 - 1.0) * rng.exponential(1.0, n))
    else:
        scale = np.full(n, design.event_sd_scale)
    error[:, t:] *= scale[:, None]
    stock = alpha[:, None] + beta[:, None] * market + error
    stock[:, t + design.pre] += design.abnormal_return
    return {"stock": stock, "market": market, "alpha": alpha, "beta": beta, "sd": sd}


def event_cars(design: Design, data: dict[str, np.ndarray], *, estimation_error: bool = True):
    """CAR, its t statistic and degrees of freedom for every simulated event."""
    t = design.estimation_days
    results = []
    for stock, market in zip(data["stock"], data["market"]):
        model = fit_market_model(stock[:t], market[:t])
        results.append(
            cumulative_abnormal_return(
                model, stock[t:], market[t:], estimation_error=estimation_error
            )
        )
    cars = np.array([r.car for r in results])
    scars = np.array([r.t_stat for r in results])
    p_values = np.array([r.p_value for r in results])
    dofs = np.array([r.dof for r in results])
    return cars, scars, p_values, dofs
