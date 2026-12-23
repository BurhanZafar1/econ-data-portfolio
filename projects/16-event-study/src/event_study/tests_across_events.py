"""Tests of the average cumulative abnormal return across many events.

Three tests, all of the null that the mean cumulative abnormal return is zero.

* Cross sectional t: the mean CAR over its own cross sectional standard error.
* Patell (1976): each CAR is divided by its own standard error from the estimation
  window, and the standardized values are summed. It assumes the event leaves the
  variance of returns unchanged.
* Boehmer, Musumeci and Poulsen (1991): the same standardized values, but their spread
  is measured across events in the event window itself, so a rise in variance at the
  event does not inflate the statistic.

All three assume the events are independent of each other. Events that share a calendar
date are not, and none of these tests is valid for them without a correction.

Patell, J. (1976), Journal of Accounting Research 14(2).
Boehmer, E., Musumeci, J. and Poulsen, A. (1991), Journal of Financial Economics 30(2).
"""

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # not a pytest class

    name: str
    mean_car: float
    stat: float
    p: float
    n_events: int


def _check(results):
    results = list(results)
    if len(results) < 2:
        raise ValueError("need at least 2 events")
    return results


def cross_sectional_t(results) -> TestResult:
    results = _check(results)
    cars = np.array([r.car for r in results])
    n = cars.size
    stat = cars.mean() / (cars.std(ddof=1) / np.sqrt(n))
    p = float(2 * stats.t.sf(abs(stat), n - 1))
    return TestResult("cross sectional t", float(cars.mean()), float(stat), p, n)


def patell_z(results) -> TestResult:
    """Sum of standardized CARs over the square root of the sum of their variances.

    A standardized CAR is Student t with n - 2 degrees of freedom under the null, so
    its variance is (n - 2) / (n - 4), which needs more than 4 estimation days.
    """
    results = _check(results)
    if min(r.dof for r in results) <= 2:
        raise ValueError("the Patell test needs more than 4 days in every estimation window")
    scars = np.array([r.scar for r in results])
    variances = np.array([r.dof / (r.dof - 2) for r in results])
    stat = scars.sum() / np.sqrt(variances.sum())
    p = float(2 * stats.norm.sf(abs(stat)))
    return TestResult("Patell", float(np.mean([r.car for r in results])), float(stat), p, scars.size)


def bmp_t(results) -> TestResult:
    results = _check(results)
    scars = np.array([r.scar for r in results])
    n = scars.size
    stat = scars.mean() / (scars.std(ddof=1) / np.sqrt(n))
    p = float(2 * stats.t.sf(abs(stat), n - 1))
    return TestResult("BMP", float(np.mean([r.car for r in results])), float(stat), p, n)


ALL_TESTS = (cross_sectional_t, patell_z, bmp_t)
