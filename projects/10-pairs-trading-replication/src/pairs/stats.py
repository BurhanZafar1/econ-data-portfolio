"""Inference: Newey-West errors, stationary bootstrap, Sharpe ratios, deflated Sharpe ratio."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

# The Sharpe ratio functions live in the repository's shared module so that projects 10 and 12
# use one tested copy. The names below are kept so that run.py and the tests read as before.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "shared"))
from backtest_stats import (  # noqa: E402, F401
    deflated_sharpe,
    expected_max_sharpe,
    probabilistic_sharpe,
)
from backtest_stats import sharpe_ratio as sharpe  # noqa: E402, F401


def newey_west_se(x: np.ndarray, lags: int = 6) -> float:
    """HAC standard error of the sample mean with Bartlett weights (GGR use 6 lags)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    e = x - x.mean()
    s = e @ e / n
    for lag in range(1, lags + 1):
        s += 2.0 * (1.0 - lag / (lags + 1.0)) * (e[lag:] @ e[:-lag]) / n
    return float(np.sqrt(s / n))


def stationary_bootstrap_means(
    x: np.ndarray, mean_block: float, n_boot: int, rng: np.random.Generator
) -> np.ndarray:
    """Politis and Romano (1994) stationary bootstrap distribution of the mean."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    p = 1.0 / mean_block
    out = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        idx[0] = rng.integers(n)
        new_block = rng.random(n) < p
        starts = rng.integers(n, size=n)
        for t in range(1, n):
            idx[t] = starts[t] if new_block[t] else (idx[t - 1] + 1) % n
        out[b] = x[idx].mean()
    return out
