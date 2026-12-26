"""Arriaga decomposition of a difference in life expectancy at birth by age group.

Arriaga (1984), in the notation of Preston, Heuveline and Guillot (2001), chapter 3.
Table 1 is the starting table and table 2 the ending one. For a closed age group
that starts at exact age x and is n years wide, the contribution to e0(2) - e0(1) is

    direct    (l1x / l1_0) * (L2x / l2x - L1x / l1x)
    indirect  (T2(x+n) / l2_0) * (l1x / l2x - l1(x+n) / l2(x+n))

The direct part is the change in years lived inside the group by those who reach
it. The indirect part, which here includes what Arriaga calls the interaction, is
the years lived above the group by the extra survivors, at the death rates of
table 2. For the open group there is nobody above, so the contribution is

    (l1x / l1_0) * (T2x / l2x - T1x / l1x)

The contributions add up to e0(2) - e0(1) exactly. The split depends on which table
is called the first one: decomposing from 2 to 1 does not give the same numbers
with the sign changed. `arriaga_symmetric` averages the two directions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

NEEDED = ["age", "lx", "Lx", "Tx"]


def _columns(table: pd.DataFrame, name: str):
    missing = set(NEEDED) - set(table.columns)
    if missing:
        raise ValueError(f"{name} is missing columns: {sorted(missing)}")
    t = table.sort_values("age")
    age, lx, Lx, Tx = (t[c].to_numpy(dtype=float) for c in NEEDED)
    if len(age) < 2:
        raise ValueError(f"{name} needs at least two age groups")
    if not np.all(np.isfinite(np.concatenate([lx, Lx, Tx]))) or np.any(lx <= 0):
        raise ValueError(f"{name} has missing values or no survivors at some age")
    return age, lx, Lx, Tx


def arriaga(table1: pd.DataFrame, table2: pd.DataFrame) -> pd.DataFrame:
    """Age contributions to e0 of `table2` minus e0 of `table1`.

    Each table has one row per age group with the columns age, lx, Lx and Tx, the
    last group open ended, as `abridged_life_table` returns them and as WHO
    publishes them. The two tables must have the same age groups; they may start
    from different numbers of births.

    Returns one row per age group with the columns age, direct, indirect and
    contribution (the sum of the two), in years of life expectancy at birth.
    """
    age1, l1, L1, T1 = _columns(table1, "table1")
    age2, l2, L2, T2 = _columns(table2, "table2")
    if age1.shape != age2.shape or np.any(age1 != age2):
        raise ValueError("the two tables must have the same age groups")

    # Put both tables on one birth each, so that the number of births they start from drops out.
    l1, L1, T1 = l1 / l1[0], L1 / l1[0], T1 / l1[0]
    l2, L2, T2 = l2 / l2[0], L2 / l2[0], T2 / l2[0]
    k = len(age1)
    direct = np.empty(k)
    indirect = np.zeros(k)
    direct[:-1] = l1[:-1] * (L2[:-1] / l2[:-1] - L1[:-1] / l1[:-1])
    indirect[:-1] = T2[1:] * (l1[:-1] / l2[:-1] - l1[1:] / l2[1:])
    direct[-1] = l1[-1] * (T2[-1] / l2[-1] - T1[-1] / l1[-1])
    return pd.DataFrame({"age": age1, "direct": direct, "indirect": indirect, "contribution": direct + indirect})


def arriaga_symmetric(table1: pd.DataFrame, table2: pd.DataFrame) -> pd.DataFrame:
    """Average of the decomposition from 1 to 2 and the one from 2 to 1 with its sign changed.

    Returns age, forward, reverse and contribution (the average). All three columns
    add up to e0 of `table2` minus e0 of `table1`.
    """
    forward = arriaga(table1, table2)
    back = arriaga(table2, table1)
    reverse = -back["contribution"]
    return pd.DataFrame({
        "age": forward["age"],
        "forward": forward["contribution"],
        "reverse": reverse,
        "contribution": (forward["contribution"] + reverse) / 2.0,
    })
