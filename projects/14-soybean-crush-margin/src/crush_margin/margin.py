"""Gross crush margin, product value shares and what moves the margin."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

POUNDS_PER_BUSHEL = 60.0  # US legal weight of a bushel of soybeans
POUNDS_PER_METRIC_TON = 2204.62262
BUSHELS_PER_METRIC_TON = POUNDS_PER_METRIC_TON / POUNDS_PER_BUSHEL  # 36.7437


@dataclass(frozen=True)
class Yields:
    """Pounds of each product from one 60 pound bushel of soybeans."""

    meal_lb: float
    oil_lb: float

    @property
    def meal_share(self) -> float:
        """Tons of meal per ton of soybeans."""
        return self.meal_lb / POUNDS_PER_BUSHEL

    @property
    def oil_share(self) -> float:
        """Tons of oil per ton of soybeans."""
        return self.oil_lb / POUNDS_PER_BUSHEL


# The convention behind the exchange "board crush": 44 lb of 48 percent protein
# meal and 11 lb of oil per bushel (the rest is hulls and waste).
BOARD = Yields(meal_lb=44.0, oil_lb=11.0)
# Sensitivity cases around the convention.
LOW_OIL = Yields(meal_lb=44.0, oil_lb=10.5)
HIGH_OIL = Yields(meal_lb=44.0, oil_lb=12.0)
HIGH_MEAL = Yields(meal_lb=47.5, oil_lb=11.0)


def crush_margin(prices: pd.DataFrame, yields: Yields = BOARD) -> pd.DataFrame:
    """Gross crush margin per metric ton and per bushel of soybeans crushed.

    margin = meal_share * meal price + oil_share * oil price - soybean price

    All prices in USD per metric ton. "Gross" means before processing cost,
    energy, freight and basis, so it is not a processor's profit.
    """
    out = pd.DataFrame(index=prices.index)
    out["meal_value"] = yields.meal_share * prices["meal"]
    out["oil_value"] = yields.oil_share * prices["oil"]
    out["product_value"] = out["meal_value"] + out["oil_value"]
    out["soybean_cost"] = prices["soybeans"]
    out["margin_usd_per_ton"] = out["product_value"] - out["soybean_cost"]
    out["margin_usd_per_bushel"] = out["margin_usd_per_ton"] / BUSHELS_PER_METRIC_TON
    out["margin_pct_of_soybean_cost"] = 100 * out["margin_usd_per_ton"] / out["soybean_cost"]
    out["oil_share_of_product_value_pct"] = 100 * out["oil_value"] / out["product_value"]
    return out


def change_decomposition(prices: pd.DataFrame, yields: Yields = BOARD) -> pd.Series:
    """Share of the variance of monthly margin changes that comes from each price.

    The monthly change in the margin is an exact sum of three parts:
        d margin = meal_share * d meal + oil_share * d oil - d soybeans
    so var(d margin) = sum over parts of cov(part, d margin). Each share is
    cov(part, d margin) / var(d margin) and the three shares sum to one. A
    negative share means that part usually offsets the others.
    """
    d = prices.diff().dropna()
    parts = pd.DataFrame(
        {
            "meal": yields.meal_share * d["meal"],
            "oil": yields.oil_share * d["oil"],
            "soybeans": -d["soybeans"],
        }
    )
    total = parts.sum(axis=1)
    variance = total.var(ddof=1)
    return parts.apply(lambda part: part.cov(total)) / variance


def ar1_half_life(series: pd.Series) -> dict[str, float]:
    """Fit y_t = a + rho * y_{t-1} + e_t by least squares.

    Returns rho, its conventional standard error, the long run mean a / (1 - rho)
    and the half life of a deviation in months, ln(0.5) / ln(rho). The half life
    is nan unless 0 < rho < 1.
    """
    y = series.to_numpy(dtype=float)
    lagged, current = y[:-1], y[1:]
    x = np.column_stack([np.ones_like(lagged), lagged])
    coef, *_ = np.linalg.lstsq(x, current, rcond=None)
    resid = current - x @ coef
    dof = len(current) - 2
    cov = (resid @ resid / dof) * np.linalg.inv(x.T @ x)
    rho = float(coef[1])
    valid = 0 < rho < 1
    return {
        "rho": rho,
        "rho_se": float(np.sqrt(cov[1, 1])),
        "long_run_mean": float(coef[0] / (1 - rho)) if valid else float("nan"),
        "half_life_months": float(np.log(0.5) / np.log(rho)) if valid else float("nan"),
        "n_obs": int(len(current)),
    }


def summary_by_period(margin: pd.DataFrame, edges: list[str]) -> pd.DataFrame:
    """Mean, standard deviation, minimum and maximum of the margin by period.

    edges are period start months, for example ["1992-01", "2000-01"]; the last
    period runs to the end of the data.
    """
    rows = []
    starts = [pd.Timestamp(e) for e in edges]
    ends = starts[1:] + [margin.index.max() + pd.offsets.MonthBegin(1)]
    for start, end in zip(starts, ends):
        block = margin[(margin.index >= start) & (margin.index < end)]
        if block.empty:
            continue
        m = block["margin_usd_per_bushel"]
        rows.append(
            {
                "period": f"{block.index.min():%Y-%m} to {block.index.max():%Y-%m}",
                "months": len(block),
                "mean_margin_usd_per_bushel": m.mean(),
                "sd_margin_usd_per_bushel": m.std(ddof=1),
                "min_margin_usd_per_bushel": m.min(),
                "max_margin_usd_per_bushel": m.max(),
                "mean_margin_pct_of_soybean_cost": block["margin_pct_of_soybean_cost"].mean(),
                "mean_oil_share_of_product_value_pct": block["oil_share_of_product_value_pct"].mean(),
            }
        )
    return pd.DataFrame(rows)
