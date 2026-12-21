"""How much the long run betas depend on the number of lags, and how they compare with the cycle betas.

The pass-through regression is run with 3, 6 and 9 lags of the funds rate change
(``run.py`` writes all three to ``output/pass_through_all.csv``). This module sets
those estimates beside the cycle betas in ``output/cycle_betas.csv``:

* the up beta against the cycle beta of a hiking cycle,
* the down beta against the cycle beta of a cutting cycle,

each measured two ways, at the end of the cycle window and at the Fed's last move.

Two cautions that the tables cannot show by themselves. The regression and the
cycle beta are computed from the same months, so their agreement is a check on
the arithmetic and on the lag length, not independent evidence. And the cycle
beta is a ratio of two observed changes with no standard error, so a gap stated
in regression standard errors only says whether the cycle beta lies inside the
sampling noise of the regression estimate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

DIRECTIONS = {"up": "hike", "down": "cut"}


def parameters(max_lag: int) -> int:
    """Number of coefficients in the lag model: a constant plus up and down lags 0..max_lag."""
    if max_lag < 0:
        raise ValueError("max_lag must be zero or more")
    return 1 + 2 * (max_lag + 1)


def _one_sample(pass_through: pd.DataFrame, sample: str) -> pd.DataFrame:
    rows = pass_through[pass_through["sample"] == sample]
    if rows.empty:
        raise ValueError(f"no rows for sample {sample!r}")
    if rows.duplicated(["product", "max_lag"]).any():
        raise ValueError("a product appears twice for the same lag length")
    counts = rows.groupby("product")["max_lag"].nunique()
    if counts.nunique() != 1:
        raise ValueError("the products do not all have the same lag lengths")
    return rows


def _cycle_rows(cycles: pd.DataFrame, name: str, direction: str) -> pd.DataFrame:
    rows = cycles[cycles["cycle"] == name]
    if rows.empty:
        raise ValueError(f"no cycle named {name!r}")
    if not rows["direction"].eq(direction).all():
        raise ValueError(f"{name!r} is not a {direction} cycle")
    if rows["product"].duplicated().any():
        raise ValueError(f"a product appears twice in {name!r}")
    return rows.set_index("product")


def lag_comparison(
    pass_through: pd.DataFrame, cycles: pd.DataFrame, sample: str, hike_cycle: str, cut_cycle: str
) -> pd.DataFrame:
    """One row per product, lag length and direction: regression beta beside the cycle beta.

    ``gap`` is the regression beta minus the cycle beta at the end of the window and
    ``gap_in_se`` is that gap divided by the regression standard error. The columns
    ending in ``_last_move`` repeat both with the cycle beta measured at the month the
    Fed finished moving. ``ci_low`` and ``ci_high`` are a 95 percent interval from the
    t distribution with nobs minus the number of coefficients degrees of freedom, the
    same reference distribution ``regression.estimate_pass_through`` uses.
    """
    rows = _one_sample(pass_through, sample)
    cycle_of = {"up": _cycle_rows(cycles, hike_cycle, "hike"), "down": _cycle_rows(cycles, cut_cycle, "cut")}
    names = {"up": hike_cycle, "down": cut_cycle}
    out = []
    for row in rows.itertuples(index=False):
        dof = row.nobs - parameters(row.max_lag)
        if dof <= 0:
            raise ValueError(f"{row.max_lag} lags leave no degrees of freedom with {row.nobs} observations")
        critical = float(stats.t.ppf(0.975, dof))
        for direction in DIRECTIONS:
            if row.product not in cycle_of[direction].index:
                raise ValueError(f"{row.product!r} is missing from {names[direction]!r}")
            cycle = cycle_of[direction].loc[row.product]
            beta, se = getattr(row, f"beta_{direction}"), getattr(row, f"se_{direction}")
            if not se > 0:
                raise ValueError("a standard error is zero, negative or missing")
            out.append(
                {
                    "product": row.product,
                    "max_lag": row.max_lag,
                    "direction": direction,
                    "nobs": row.nobs,
                    "dof": dof,
                    "regression_beta": beta,
                    "se": se,
                    "ci_low": beta - critical * se,
                    "ci_high": beta + critical * se,
                    "cycle": names[direction],
                    "cycle_beta": cycle["beta"],
                    "gap": beta - cycle["beta"],
                    "gap_in_se": (beta - cycle["beta"]) / se,
                    "cycle_beta_last_move": cycle["beta_at_last_move"],
                    "gap_last_move": beta - cycle["beta_at_last_move"],
                    "gap_last_move_in_se": (beta - cycle["beta_at_last_move"]) / se,
                }
            )
    return pd.DataFrame(out)


def lag_range(comparison: pd.DataFrame) -> pd.DataFrame:
    """One row per product and direction: how far the beta moves across the lag lengths.

    ``range_in_se`` divides the range by the smallest standard error among the lag
    lengths, so it is the least favourable statement of the spread. ``inside_all``
    is True when the cycle beta lies inside the 95 percent interval at every lag
    length; ``inside_all_last_move`` is the same for the beta at the last move.
    """
    out = []
    for (product, direction), rows in comparison.groupby(["product", "direction"], sort=False):
        betas = rows["regression_beta"]
        inside = rows["cycle_beta"].between(rows["ci_low"], rows["ci_high"])
        inside_last = rows["cycle_beta_last_move"].between(rows["ci_low"], rows["ci_high"])
        out.append(
            {
                "product": product,
                "direction": direction,
                "lags": " ".join(str(k) for k in rows["max_lag"]),
                "beta_min": betas.min(),
                "beta_max": betas.max(),
                "range": betas.max() - betas.min(),
                "se_min": rows["se"].min(),
                "se_max": rows["se"].max(),
                "range_in_se": (betas.max() - betas.min()) / rows["se"].min(),
                "largest_abs_gap": rows["gap"].abs().max(),
                "largest_abs_gap_last_move": rows["gap_last_move"].abs().max(),
                "inside_all": bool(inside.all()),
                "inside_all_last_move": bool(inside_last.all()),
            }
        )
    return pd.DataFrame(out)


def asymmetry_by_lag(pass_through: pd.DataFrame, sample: str, level: float = 0.05) -> pd.DataFrame:
    """One row per product: the up minus down difference and its p value at each lag length.

    ``verdicts_agree`` is False when the difference is significant at ``level`` for
    some lag lengths and not for others, or changes sign across them.
    """
    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")
    rows = _one_sample(pass_through, sample)
    diff = rows.pivot(index="product", columns="max_lag", values="asym_diff")
    p = rows.pivot(index="product", columns="max_lag", values="asym_p")
    table = pd.concat(
        [diff.add_prefix("diff_lag_"), p.add_prefix("p_lag_")], axis=1
    )
    significant = p < level
    same_sign = np.sign(diff).nunique(axis=1).eq(1)
    table["verdicts_agree"] = (significant.all(axis=1) | ~significant.any(axis=1)) & same_sign
    order = list(dict.fromkeys(rows["product"]))
    table = table.loc[order].reset_index()
    table.columns.name = None
    return table
