"""Simulated events with a known answer, to check the size and power of the tests.

Every number here is drawn from a random number generator. Nothing is market data.
"""

import numpy as np

from .market_model import event_test, fit_market_model, windows
from .tests_across_events import ALL_TESTS


def simulate_event(rng, estimation=250, gap=10, pre=1, post=1, effect=0.0, variance_ratio=1.0,
                   market_mean=0.0004, market_sd=0.01):
    """One stock around one event. Returns stock returns, market returns and the event position.

    beta is uniform on 0.5 to 1.5 and the daily residual standard deviation is uniform on
    1 to 3 percent, so stocks differ in how noisy they are. `effect` is added to the
    return on the event day. `variance_ratio` multiplies the residual variance on every
    day of the event window.
    """
    n_obs = estimation + gap + pre + post + 1
    event_pos = estimation + gap + pre
    market = rng.normal(market_mean, market_sd, n_obs)
    beta = rng.uniform(0.5, 1.5)
    sigma = rng.uniform(0.01, 0.03)
    noise = rng.normal(0.0, sigma, n_obs)
    noise[event_pos - pre:] *= np.sqrt(variance_ratio)
    stock = beta * market + noise
    stock[event_pos] += effect
    return stock, market, event_pos


def one_study(rng, n_events=50, **kwargs):
    """Event results for `n_events` independent simulated events."""
    window_args = {k: kwargs[k] for k in ("estimation", "gap", "pre", "post") if k in kwargs}
    results = []
    for _ in range(n_events):
        stock, market, event_pos = simulate_event(rng, **kwargs)
        est, evt = windows(event_pos, stock.size, **window_args)
        model = fit_market_model(stock[est], market[est])
        results.append(event_test(stock[evt], market[evt], model))
    return results


def rejection_rates(seed, reps=2000, level=0.05, n_events=50, **kwargs):
    """Share of simulated studies in which each test rejects at `level`, two sided."""
    rng = np.random.default_rng(seed)
    counts = {test.__name__: 0 for test in ALL_TESTS}
    for _ in range(reps):
        results = one_study(rng, n_events=n_events, **kwargs)
        for test in ALL_TESTS:
            counts[test.__name__] += test(results).p < level
    return {name: count / reps for name, count in counts.items()}
