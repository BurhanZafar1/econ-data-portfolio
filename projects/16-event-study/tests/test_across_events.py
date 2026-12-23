import numpy as np
import pytest
from scipy import stats

from event_study.market_model import EventResult
from event_study.simulate import one_study, rejection_rates, simulate_event
from event_study.tests_across_events import bmp_t, cross_sectional_t, patell_z


def make(cars, ses, dof=100):
    return [EventResult(c, s, c / s, 0.0, c / s, dof) for c, s in zip(cars, ses)]


def test_statistics_by_hand():
    # CARs 0.01, 0.03, 0.02, -0.02 with standard errors 0.01, 0.02, 0.04, 0.02.
    # Mean CAR 0.01. Deviations 0, 0.02, 0.01, -0.03; sum of squares 0.0014; sd = sqrt(0.0014 / 3).
    # Standardized: 1, 1.5, 0.5, -1. Sum 2, mean 0.5. Deviations 0.5, 1, 0, -1.5; sum of squares 3.5.
    results = make([0.01, 0.03, 0.02, -0.02], [0.01, 0.02, 0.04, 0.02], dof=100)
    cs = cross_sectional_t(results)
    assert cs.mean_car == pytest.approx(0.01)
    assert cs.stat == pytest.approx(0.01 / (np.sqrt(0.0014 / 3) / 2))
    assert cs.p == pytest.approx(2 * stats.t.sf(cs.stat, 3))
    patell = patell_z(results)
    assert patell.stat == pytest.approx(2 / np.sqrt(4 * 100 / 98))
    assert patell.p == pytest.approx(2 * stats.norm.sf(patell.stat))
    bmp = bmp_t(results)
    assert bmp.stat == pytest.approx(0.5 / (np.sqrt(3.5 / 3) / 2))
    assert bmp.n_events == 4


def test_cross_sectional_t_matches_scipy():
    rng = np.random.default_rng(5)
    cars = rng.normal(0.004, 0.03, 40)
    results = make(cars, np.full(40, 0.03))
    ours = cross_sectional_t(results)
    theirs = stats.ttest_1samp(cars, 0.0)
    assert ours.stat == pytest.approx(theirs.statistic)
    assert ours.p == pytest.approx(theirs.pvalue)


def test_too_few_events_or_days_is_refused():
    with pytest.raises(ValueError, match="at least 2 events"):
        bmp_t(make([0.01], [0.01]))
    with pytest.raises(ValueError, match="more than 4 days"):
        patell_z(make([0.01, 0.02], [0.01, 0.01], dof=2))


def test_simulated_event_has_the_requested_shape_and_effect():
    stock, market, pos = simulate_event(np.random.default_rng(6), estimation=100, gap=5, pre=2, post=3)
    assert stock.size == market.size == 100 + 5 + 2 + 3 + 1
    assert pos == 107
    a = simulate_event(np.random.default_rng(7), effect=0.0)[0]
    b = simulate_event(np.random.default_rng(7), effect=0.04)[0]
    diff = b - a
    assert diff[261] == pytest.approx(0.04)
    assert np.count_nonzero(np.abs(diff) > 1e-12) == 1


def test_standardized_car_has_unit_scale_under_the_null():
    # Under the null a standardized CAR is Student t with 248 degrees of freedom: mean 0, variance 248 / 246.
    results = one_study(np.random.default_rng(8), n_events=4000)
    scars = np.array([r.scar for r in results])
    assert abs(scars.mean()) < 3 / np.sqrt(4000)
    assert scars.var(ddof=1) == pytest.approx(248 / 246, abs=0.08)


def test_size_is_near_five_percent_under_the_null():
    # 400 studies: the Monte Carlo standard error of a 5 percent rate is 1.1 points, so 1.5 to 8.5 is three standard errors.
    rates = rejection_rates(seed=9, reps=400, n_events=30)
    for name, rate in rates.items():
        assert 0.015 <= rate <= 0.085, name


def test_patell_over_rejects_when_the_event_raises_variance_and_bmp_does_not():
    rates = rejection_rates(seed=10, reps=400, n_events=30, variance_ratio=2.0)
    assert rates["patell_z"] > 0.12
    assert 0.015 <= rates["bmp_t"] <= 0.085
    assert 0.015 <= rates["cross_sectional_t"] <= 0.085
