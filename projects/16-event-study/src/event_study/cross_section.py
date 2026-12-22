"""Tests that the average cumulative abnormal return across events is zero.

Three tests, all of which assume the events are independent of each other. That
fails when event windows overlap in calendar time (for example one announcement
day shared by many firms), and none of these tests corrects for it.

Cross sectional t test
    The mean CAR divided by the standard error from the spread of the CARs
    across events. It uses nothing from the estimation window, so it is valid
    when the event itself raises the variance of returns, but it gives every
    event the same weight however noisy its stock.

Patell test (Patell, 1976, Journal of Accounting Research 14(2), 246-276)
    Each CAR is divided by its own standard deviation from the estimation window
    (the standardized CAR, SCAR). Under no event effect each SCAR is Student t
    with T_i - 2 degrees of freedom, with variance (T_i - 2) / (T_i - 4), so

        Z = sum(SCAR_i) / sqrt(sum((T_i - 2) / (T_i - 4)))

    is close to standard normal. Here the SCAR is standardized at the level of
    the CAR with the full covariance of the abnormal returns, as in Campbell, Lo
    and MacKinlay (1997), equation 4.4.24. The test is more powerful when stocks
    differ in volatility, but it takes the variance from before the event, so it
    rejects too often when the event raises the variance.

BMP test (Boehmer, Musumeci and Poulsen, 1991, Journal of Financial Economics
30(2), 253-272)
    The mean SCAR divided by the standard error from the spread of the SCARs
    across events. It keeps the standardization and takes the variance from the
    event window, so an increase in variance at the event does not distort it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # not a pytest class

    name: str
    estimate: float  # mean CAR or mean SCAR
    statistic: float
    p_value: float  # two sided
    n_events: int


def _values(values, minimum: int) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    if values.ndim != 1:
        raise ValueError("expected one value per event")
    if values.size < minimum:
        raise ValueError(f"need at least {minimum} events")
    if not np.isfinite(values).all():
        raise ValueError("values contain missing or infinite entries")
    return values


def _t_on_mean(values: np.ndarray, name: str) -> TestResult:
    n = values.size
    if np.ptp(values) == 0.0:
        raise ValueError("the values do not vary across events")
    spread = values.std(ddof=1)
    statistic = values.mean() / (spread / np.sqrt(n))
    p_value = float(2.0 * stats.t.sf(abs(statistic), n - 1))
    return TestResult(name, float(values.mean()), float(statistic), p_value, n)


def cross_sectional_test(cars) -> TestResult:
    """t test of the mean CAR with the standard error from the spread across events."""
    return _t_on_mean(_values(cars, 2), "cross sectional t")


def patell_test(scars, dofs) -> TestResult:
    """Patell Z from standardized CARs and the degrees of freedom of each market model."""
    scars = _values(scars, 1)
    dofs = np.broadcast_to(np.asarray(dofs, dtype=float), scars.shape)
    if (dofs <= 2).any():
        raise ValueError("each estimation window needs at least 5 days for the Patell test")
    statistic = scars.sum() / np.sqrt((dofs / (dofs - 2.0)).sum())
    p_value = float(2.0 * stats.norm.sf(abs(statistic)))
    return TestResult("Patell", float(scars.mean()), float(statistic), p_value, scars.size)


def bmp_test(scars) -> TestResult:
    """Boehmer, Musumeci and Poulsen t test on the standardized CARs."""
    return _t_on_mean(_values(scars, 2), "BMP")
