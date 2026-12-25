"""Abridged period life table from age specific death rates.

Notation follows Preston, Heuveline and Guillot (2001), chapter 3. For an age group
that starts at exact age x and is n years wide:

    mx   death rate in the group, deaths per person year
    ax   average years lived in the group by those who die in it
    qx   probability that a person alive at x dies before x + n
    lx   survivors to exact age x out of `radix` births
    dx   deaths in the group, lx * qx
    Lx   person years lived in the group
    Tx   person years lived above age x
    ex   expectation of life at age x, Tx / lx

The step from rates to probabilities is

    qx = n * mx / (1 + (n - ax) * mx)

which is exact when mx and ax are the life table's own values. The last group is
open ended: everyone alive at its start dies in it, so qx = 1.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

COLUMNS = ["age", "n", "mx", "ax", "qx", "lx", "dx", "Lx", "Tx", "ex"]


def _check_ages(ages) -> np.ndarray:
    ages = np.asarray(ages, dtype=float)
    if ages.ndim != 1 or len(ages) < 2:
        raise ValueError("ages must be a one dimensional list of at least two starting ages")
    if ages[0] != 0:
        raise ValueError("the first age group must start at age 0")
    if np.any(np.diff(ages) <= 0):
        raise ValueError("ages must be strictly increasing")
    return ages


def who_ax(ages, infant_ax: float = 0.1) -> np.ndarray:
    """Years lived by those who die in each closed age group, as in the WHO tables.

    `infant_ax` of a year for infants, 1.6 years for ages 1 to 4, and half the width
    of every later group. These are the values that the WHO Global Health
    Observatory tables for 2000 and 2019 imply (see tests/test_who.py); they are not
    taken from a WHO methods document. The WHO tables use 0.1 for infants in some
    countries and 0.3 in others, the same in both years for every country, so the
    infant value has to be supplied for a country in the second set (Pakistan is
    one). The open group gets NaN because its person years come from the closing
    rule and not from an ax.
    """
    ages = _check_ages(ages)
    if not 0 <= infant_ax <= 1:
        raise ValueError("infant_ax must lie between 0 and 1")
    widths = np.diff(ages)
    ax = widths / 2.0
    for i, (start, width) in enumerate(zip(ages[:-1], widths)):
        if start == 0 and width == 1:
            ax[i] = infant_ax
        elif start == 1 and width == 4:
            ax[i] = 1.6
    return np.append(ax, np.nan)


def abridged_life_table(ages, mx, ax=None, radix: float = 100_000.0, open_ex: float | None = None) -> pd.DataFrame:
    """Build a life table from death rates by age group.

    ages     starting age of each group, beginning at 0; the last group is open ended
    mx       death rate in each group, deaths per person year, all positive
    ax       years lived in each closed group by those who die in it; the entry for
             the open group is ignored. Defaults to `who_ax(ages)`, which uses
             0.1 of a year for infants.
    radix    number of births the table starts from
    open_ex  expectation of life at the start of the open group. If None, the open
             group is closed with 1 / mx, which is exact only when the death rate
             given for the open group is the life table's own (deaths over person
             years in the stationary population).

    Returns one row per age group with the columns in `COLUMNS`.
    """
    ages = _check_ages(ages)
    mx = np.asarray(mx, dtype=float)
    if mx.shape != ages.shape:
        raise ValueError("mx must have one value per age group")
    if np.any(~np.isfinite(mx)) or np.any(mx <= 0):
        raise ValueError("death rates must be positive and finite")
    if radix <= 0:
        raise ValueError("radix must be positive")
    ax = who_ax(ages) if ax is None else np.asarray(ax, dtype=float).copy()
    if ax.shape != ages.shape:
        raise ValueError("ax must have one value per age group")

    k = len(ages)
    n = np.append(np.diff(ages), np.nan)
    closed = slice(0, k - 1)
    if np.any(~np.isfinite(ax[closed])) or np.any(ax[closed] < 0) or np.any(ax[closed] > n[closed]):
        raise ValueError("each ax must lie between 0 and the width of its age group")

    qx = np.ones(k)
    qx[closed] = n[closed] * mx[closed] / (1.0 + (n[closed] - ax[closed]) * mx[closed])
    if np.any(qx[closed] >= 1):
        raise ValueError("a closed age group has a probability of dying of 1 or more; check mx and ax")

    lx = radix * np.append(1.0, np.cumprod(1.0 - qx[closed]))
    dx = lx * qx
    Lx = np.empty(k)
    Lx[closed] = n[closed] * lx[1:] + ax[closed] * dx[closed]
    if open_ex is None:
        open_ex = 1.0 / mx[-1]
    elif not np.isfinite(open_ex) or open_ex <= 0:
        raise ValueError("open_ex must be positive")
    Lx[-1] = lx[-1] * open_ex
    ax[-1] = open_ex
    Tx = np.cumsum(Lx[::-1])[::-1]
    ex = Tx / lx
    return pd.DataFrame(dict(zip(COLUMNS, [ages, n, mx, ax, qx, lx, dx, Lx, Tx, ex])))


def implied_ax(ages, lx, dx, Lx) -> np.ndarray:
    """Recover ax from a published table: ax = (Lx - n * l(x+n)) / dx.

    For the open group this is Lx / dx, the expectation of life at its start.
    """
    ages = _check_ages(ages)
    lx, dx, Lx = (np.asarray(v, dtype=float) for v in (lx, dx, Lx))
    n = np.append(np.diff(ages), 0.0)
    l_next = np.append(lx[1:], 0.0)
    return (Lx - n * l_next) / dx
