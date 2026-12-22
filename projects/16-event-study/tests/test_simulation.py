"""Known answer tests on simulated data: the tests reject at their stated rate when
there is no event effect and find an effect that was put in."""

import numpy as np
import pytest

from event_study.cross_section import bmp_test, cross_sectional_test, patell_test
from event_study.simulate import Design, event_cars, simulate_events


def _within_binomial_bounds(rate, n, nominal=0.05, z=3.5):
    return abs(rate - nominal) <= z * np.sqrt(nominal * (1 - nominal) / n)


def test_shapes_and_event_day():
    design = Design(n_events=7, estimation_days=30, pre=2, post=1)
    a = simulate_events(design, np.random.default_rng(1))
    assert a["stock"].shape == a["market"].shape == (7, 34)
    shocked = Design(n_events=7, estimation_days=30, pre=2, post=1, abnormal_return=0.03)
    b = simulate_events(shocked, np.random.default_rng(1))
    difference = b["stock"] - a["stock"]
    assert difference[:, 32] == pytest.approx(0.03)
    assert np.delete(difference, 32, axis=1) == pytest.approx(0.0, abs=1e-15)


def test_design_rejects_a_variance_cut():
    with pytest.raises(ValueError):
        simulate_events(Design(event_sd_scale=0.5), np.random.default_rng(0))


def test_single_event_test_has_the_stated_size():
    # 4,000 independent events with a short estimation window and a long event
    # window, where the estimation error matters most.
    design = Design(n_events=4000, estimation_days=30, pre=10, post=10)
    data = simulate_events(design, np.random.default_rng(2))
    *_, exact_p, _ = event_cars(design, data)
    *_, simple_p, _ = event_cars(design, data, estimation_error=False)
    assert _within_binomial_bounds((exact_p < 0.05).mean(), 4000)
    assert (simple_p < 0.05).mean() > 0.10  # the shortcut rejects far too often


def test_average_tests_have_the_stated_size_and_find_a_real_effect():
    rng = np.random.default_rng(3)
    null = Design(n_events=30, estimation_days=100)
    effect = Design(n_events=30, estimation_days=100, abnormal_return=0.02)
    reps = 400
    rejections = {name: [0, 0] for name in ("cross", "patell", "bmp")}
    for _ in range(reps):
        for column, design in enumerate((null, effect)):
            cars, scars, _, dofs = event_cars(design, simulate_events(design, rng))
            rejections["cross"][column] += cross_sectional_test(cars).p_value < 0.05
            rejections["patell"][column] += patell_test(scars, dofs).p_value < 0.05
            rejections["bmp"][column] += bmp_test(scars).p_value < 0.05
    for name, (under_null, under_effect) in rejections.items():
        assert _within_binomial_bounds(under_null / reps, reps), name
        assert under_effect / reps > 0.5, name


def test_mean_car_recovers_the_injected_effect():
    design = Design(n_events=5000, estimation_days=100, abnormal_return=0.02)
    cars, *_ = event_cars(design, simulate_events(design, np.random.default_rng(4)))
    standard_error = cars.std(ddof=1) / np.sqrt(cars.size)
    assert abs(cars.mean() - 0.02) < 3.5 * standard_error
