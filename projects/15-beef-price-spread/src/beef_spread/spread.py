"""Price spreads and shares of the retail beef dollar.

The retail value splits exactly into three parts:

    retail = net_farm + (wholesale - net_farm) + (retail - wholesale)

the farm value, the farm to wholesale spread (slaughter and packing) and the
wholesale to retail spread (distribution and retailing). Dividing by the retail
value gives three shares that sum to one. A spread is a gross margin for the whole
stage: it covers labor, transport, energy, shrink and profit, and is not profit.
"""

from __future__ import annotations

import pandas as pd

SHARE_COLUMNS = ["farm_share", "packer_share", "retail_share"]


def add_spreads(panel: pd.DataFrame) -> pd.DataFrame:
    """Add the three spreads and the three shares of the retail value."""
    out = panel.copy()
    out["farm_to_wholesale"] = out["wholesale"] - out["net_farm"]
    out["wholesale_to_retail"] = out["retail"] - out["wholesale"]
    out["farm_to_retail"] = out["retail"] - out["net_farm"]
    out["farm_share"] = out["net_farm"] / out["retail"]
    out["packer_share"] = out["farm_to_wholesale"] / out["retail"]
    out["retail_share"] = out["wholesale_to_retail"] / out["retail"]
    return out


def period_label(month: pd.Period, starts: list[str]) -> str:
    """Label of the period a month falls in, given the first month of each period."""
    bounds = [pd.Period(s, freq="M") for s in starts]
    if month < bounds[0]:
        raise ValueError(f"{month} is before the first period")
    index = max(i for i, b in enumerate(bounds) if month >= b)
    return starts[index]


def summary_by_period(spreads: pd.DataFrame, starts: list[str]) -> pd.DataFrame:
    """Mean values, spreads and shares for each period, with the month count.

    Shares are the mean of the monthly shares, so the three still sum to one.
    """
    labels = [period_label(m, starts) for m in spreads.index]
    grouped = spreads.groupby(labels, sort=False)
    columns = ["retail", "net_farm", "farm_to_wholesale", "wholesale_to_retail", "farm_to_retail", *SHARE_COLUMNS]
    table = grouped[columns].mean()
    table.insert(0, "months", grouped.size())
    table.insert(0, "last_month", grouped.apply(lambda g: str(g.index.max())))
    table.index.name = "first_month"
    return table


def share_change(spreads: pd.DataFrame, first: tuple[str, str], last: tuple[str, str]) -> pd.Series:
    """Change in each mean share between two windows, in share points. Sums to zero."""
    before = spreads.loc[first[0] : first[1], SHARE_COLUMNS].mean()
    after = spreads.loc[last[0] : last[1], SHARE_COLUMNS].mean()
    return after - before
