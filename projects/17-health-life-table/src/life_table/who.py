"""Read the WHO life table extract and compare a rebuilt table with the published one."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .table import abridged_life_table, implied_ax, who_ax

KEYS = ["country", "year", "sex"]
PUBLISHED = ["mx", "qx", "lx", "dx", "Lx", "Tx", "ex"]


def load_who(path: Path) -> pd.DataFrame:
    """The tidy file written by get_data.py, one row per country, year, sex and age group."""
    data = pd.read_csv(path)
    missing = set(KEYS + ["age"] + PUBLISHED) - set(data.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    if data[PUBLISHED].isna().any().any():
        raise ValueError("the WHO extract has missing values")
    return data.sort_values(KEYS + ["age"]).reset_index(drop=True)


def compare_one(published: pd.DataFrame) -> dict:
    """Rebuild one published table from its death rates and measure the differences.

    Two rebuilds are made from the published mx with the WHO ax values (the infant
    value is the published table's own, rounded to one decimal). The first
    takes the expectation of life in the open group from the published table, so it
    tests every step below the open group. The second closes the table with 1 / mx,
    which is what a user holding only the death rates would have to do.
    """
    p = published.sort_values("age").reset_index(drop=True)
    ages = p["age"].to_numpy()
    open_age = int(ages[-1])
    ax = implied_ax(ages, p["lx"], p["dx"], p["Lx"])
    infant_ax = round(float(ax[0]), 1)
    rule = who_ax(ages, infant_ax=infant_ax)
    anchored = abridged_life_table(ages, p["mx"], ax=rule, open_ex=p["ex"].iloc[-1])
    closed = abridged_life_table(ages, p["mx"], ax=rule)
    life_table_rate = p["dx"].iloc[-1] / p["Lx"].iloc[-1]
    return {
        "open_age": open_age,
        "ax_age_0": ax[0],
        "ax_age_1_4": ax[1],
        "ax_later_min": ax[2:-1].min(),
        "ax_later_max": ax[2:-1].max(),
        "max_diff_qx": np.abs(anchored["qx"] - p["qx"]).max(),
        "max_rel_diff_qx": np.abs(anchored["qx"] / p["qx"] - 1).max(),
        "max_diff_lx_per_100k": np.abs(anchored["lx"] - p["lx"]).max(),
        "max_diff_ex_anchored": np.abs(anchored["ex"] - p["ex"]).max(),
        "e0_published": p["ex"].iloc[0],
        "e0_anchored": anchored["ex"].iloc[0],
        "e0_closed_with_1_over_m": closed["ex"].iloc[0],
        "e0_gap": closed["ex"].iloc[0] - p["ex"].iloc[0],
        "open_ex_published": p["ex"].iloc[-1],
        "open_ex_1_over_m": 1.0 / p["mx"].iloc[-1],
        "open_ex_gap": 1.0 / p["mx"].iloc[-1] - p["ex"].iloc[-1],
        "open_mx_published": p["mx"].iloc[-1],
        "open_mx_life_table": life_table_rate,
        "open_mx_ratio": p["mx"].iloc[-1] / life_table_rate,
        "share_reaching_open_age": p["lx"].iloc[-1] / p["lx"].iloc[0],
    }


def compare_all(data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for key, group in data.groupby(KEYS, sort=True):
        rows.append({**dict(zip(KEYS, key)), **compare_one(group)})
    return pd.DataFrame(rows)


def infant_ax_by_country(infants: pd.DataFrame) -> pd.DataFrame:
    """Infant ax implied by each row of the all country file: (L0 - l1) / d0."""
    out = infants[["country", "year"]].copy()
    out["infant_ax"] = (infants["L0"] - infants["l1"]) / infants["d0"]
    out["m0"] = infants["d0"] / infants["L0"]
    return out
