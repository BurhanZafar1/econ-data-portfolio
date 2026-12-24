"""Inference: OLS with Newey-West or clustered errors, bootstrap, Sharpe and deflated Sharpe ratios."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# The probabilistic and deflated Sharpe ratio functions live in the repository's shared module
# so that projects 10 and 12 use one tested copy. They take per period ratios, not annualized.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "shared"))
from backtest_stats import (  # noqa: E402, F401
    deflated_sharpe,
    expected_max_sharpe,
    probabilistic_sharpe,
)


@dataclass
class OLS:
    names: list[str]
    coef: np.ndarray
    se: np.ndarray
    r2: float
    nobs: int

    @property
    def t(self) -> np.ndarray:
        return self.coef / self.se

    def table(self) -> pd.DataFrame:
        return pd.DataFrame({"coef": self.coef, "se": self.se, "t": self.t}, index=self.names)


def ols(y: np.ndarray, x: np.ndarray, names: list[str], cov: str = "hc0", lags: int = 0,
        groups: np.ndarray | None = None) -> OLS:
    """OLS of y on [1, x]. cov: "nonrobust", "hc0", "nw" (Bartlett, `lags`) or "cluster" (`groups`)."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float).reshape(len(y), -1)
    X = np.column_stack([np.ones(len(y)), x])
    n, k = X.shape
    xtx_inv = np.linalg.inv(X.T @ X)
    b = xtx_inv @ X.T @ y
    u = y - X @ b
    if cov == "nonrobust":
        v = xtx_inv * (u @ u) / (n - k)
    else:
        if cov == "hc0" or (cov == "nw" and lags == 0):
            xu = X * u[:, None]
            meat = xu.T @ xu
        elif cov == "nw":
            xu = X * u[:, None]
            meat = xu.T @ xu
            for lag in range(1, lags + 1):
                w = 1.0 - lag / (lags + 1.0)
                g = xu[lag:].T @ xu[:-lag]
                meat += w * (g + g.T)
        elif cov == "cluster":
            codes, inv = np.unique(groups, return_inverse=True)
            sums = np.zeros((len(codes), k))
            np.add.at(sums, inv, X * u[:, None])
            g = len(codes)
            meat = sums.T @ sums * (g / (g - 1.0)) * ((n - 1.0) / (n - k))
        else:
            raise ValueError(cov)
        v = xtx_inv @ meat @ xtx_inv
    r2 = 1.0 - (u @ u) / np.sum((y - y.mean()) ** 2)
    return OLS(["const", *names], b, np.sqrt(np.diag(v)), float(r2), n)


def newey_west_se(x: np.ndarray, lags: int) -> float:
    """HAC standard error of a sample mean with Bartlett weights."""
    return float(ols(np.asarray(x, dtype=float), np.empty((len(x), 0)), [], cov="nw", lags=lags).se[0])


def sharpe(x: np.ndarray, periods: int = 12) -> float:
    """Annualized Sharpe ratio of excess returns."""
    x = np.asarray(x, dtype=float)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(periods))


def block_bootstrap_sharpe(x: np.ndarray, block: int, n_boot: int, rng: np.random.Generator,
                           periods: int = 12) -> np.ndarray:
    """Moving block bootstrap distribution of the annualized Sharpe ratio."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    n_blocks = int(np.ceil(n / block))
    out = np.empty(n_boot)
    for b in range(n_boot):
        starts = rng.integers(0, n - block + 1, size=n_blocks)
        idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]
        out[b] = sharpe(x[idx], periods)
    return out
