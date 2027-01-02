"""A limit on the weight of a volatility managed factor.

Moreira and Muir (2017) repeat their result with the weight capped at 1 (no
leverage) and at 1.5. Cederburg, O'Doherty, Wang and Yan (2020) limit the total
position to 5 in their base case. A cap is applied after the weight is set, so it
uses nothing the uncapped rule did not use: in a month whose weight is above the
cap the investor holds the cap, and in every other month nothing changes.

A cap is not a change of scale. It removes the largest positions only, which are
the ones taken after the calmest months, so the alpha, the Sharpe ratio and the t
statistic can all move.
"""

from __future__ import annotations

import pandas as pd


def apply_cap(series: pd.DataFrame, cap: float | None) -> pd.DataFrame:
    """Limit the weight in a frame of managed returns to `cap`.

    `series` has the columns `f` and `weight`, as returned by `managed_returns`,
    `managed_returns_reset` or `managed_returns_target`. Returns `f`, the capped
    `weight`, `managed` (the capped weight times `f`) and `binds`, which is True in
    the months whose weight was above the cap. A weight equal to the cap does not
    count as binding, since the cap changes nothing there. With `cap=None` the
    weights are returned as they are and `binds` is False throughout.
    """
    if cap is not None and not cap > 0:
        raise ValueError("cap must be positive")
    weight = series["weight"]
    if (weight < 0).any():
        raise ValueError("weights must not be negative")
    if cap is None:
        binds = pd.Series(False, index=series.index)
        capped = weight.copy()
    else:
        binds = weight > cap
        capped = weight.clip(upper=cap)
    return pd.DataFrame({"f": series["f"], "weight": capped, "managed": capped * series["f"], "binds": binds})


def binding_share(capped: pd.DataFrame) -> float:
    """Share of the months in which the cap was binding."""
    return float(capped["binds"].mean())
