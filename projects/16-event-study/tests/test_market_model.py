import numpy as np
import pytest
from scipy import stats

from event_study.market_model import (
    abnormal_return_covariance,
    abnormal_returns,
    car_variance,
    cumulative_abnormal_return,
    event_car,
    event_windows,
    fit_market_model,
)


def _sample(seed=0, t=60, length=5):
    rng = np.random.default_rng(seed)
    market = rng.normal(0.0005, 0.01, t + length)
    stock = 0.001 + 1.2 * market + rng.normal(0.0, 0.02, t + length)
    return stock, market, t


def test_hand_worked_fit():
    # market 1, 2, 3, 4 and stock 2, 3, 5, 6: slope 7/5, intercept 1/2,
    # residuals -0.1, -0.3, 0.3, 0.1, so the residual variance is 0.2 / 2.
    model = fit_market_model([2.0, 3.0, 5.0, 6.0], [1.0, 2.0, 3.0, 4.0])
    assert model.beta == pytest.approx(1.4)
    assert model.alpha == pytest.approx(0.5)
    assert model.sigma2 == pytest.approx(0.1)
    assert model.nobs == 4 and model.dof == 2
    assert model.market_mean == pytest.approx(2.5)
    assert model.market_ssd == pytest.approx(5.0)


def test_exact_line_is_recovered_and_abnormal_returns_are_zero():
    market = np.linspace(-0.02, 0.03, 40)
    stock = 0.002 - 0.7 * market
    model = fit_market_model(stock, market)
    assert model.alpha == pytest.approx(0.002)
    assert model.beta == pytest.approx(-0.7)
    assert model.sigma2 == pytest.approx(0.0, abs=1e-20)
    assert abnormal_returns(model, stock, market) == pytest.approx(0.0, abs=1e-12)


def test_fit_matches_least_squares():
    stock, market, t = _sample()
    model = fit_market_model(stock[:t], market[:t])
    design = np.column_stack([np.ones(t), market[:t]])
    coefficients, residual_ss, *_ = np.linalg.lstsq(design, stock[:t], rcond=None)
    assert [model.alpha, model.beta] == pytest.approx(list(coefficients))
    assert model.sigma2 == pytest.approx(residual_ss[0] / (t - 2))


def test_covariance_matches_matrix_formula():
    stock, market, t = _sample(1)
    model = fit_market_model(stock[:t], market[:t])
    x = np.column_stack([np.ones(t), market[:t]])
    x_star = np.column_stack([np.ones(5), market[t:]])
    expected = model.sigma2 * (np.eye(5) + x_star @ np.linalg.inv(x.T @ x) @ x_star.T)
    covariance = abnormal_return_covariance(model, market[t:])
    assert covariance == pytest.approx(expected, rel=1e-10)
    assert car_variance(model, market[t:]) == pytest.approx(expected.sum(), rel=1e-10)


def test_estimation_error_raises_the_car_variance():
    stock, market, t = _sample(2)
    model = fit_market_model(stock[:t], market[:t])
    simple = car_variance(model, market[t:], estimation_error=False)
    assert simple == pytest.approx(5 * model.sigma2)
    # the constant alone adds L^2 / T
    assert car_variance(model, market[t:]) >= simple + model.sigma2 * 25 / t


def test_injected_abnormal_return_is_recovered_exactly():
    stock, market, t = _sample(3)
    model = fit_market_model(stock[:t], market[:t])
    base = cumulative_abnormal_return(model, stock[t:], market[t:])
    shocked = stock[t:].copy()
    shocked[2] += 0.05
    after = cumulative_abnormal_return(model, shocked, market[t:])
    assert after.car - base.car == pytest.approx(0.05)
    assert after.variance == pytest.approx(base.variance)


def test_t_statistic_and_p_value():
    stock, market, t = _sample(4)
    model = fit_market_model(stock[:t], market[:t])
    result = cumulative_abnormal_return(model, stock[t:], market[t:])
    assert result.t_stat == pytest.approx(result.car / np.sqrt(result.variance))
    assert result.dof == t - 2
    assert result.p_value == pytest.approx(2 * stats.t.sf(abs(result.t_stat), t - 2))
    assert result.scar == result.t_stat


def test_t_statistic_does_not_depend_on_units():
    stock, market, t = _sample(5)
    one = event_car(stock, market, t + 2, estimation_days=50, gap=5, pre=2, post=2)
    two = event_car(100 * stock, 100 * market, t + 2, estimation_days=50, gap=5, pre=2, post=2)
    assert two.t_stat == pytest.approx(one.t_stat)
    assert two.car == pytest.approx(100 * one.car)


def test_event_windows():
    estimation, event = event_windows(200, 150, estimation_days=100, gap=10, pre=2, post=3)
    assert (event.start, event.stop) == (148, 154)
    assert (estimation.start, estimation.stop) == (38, 138)


def test_event_car_uses_those_windows():
    stock, market, _ = _sample(6, t=200, length=0)
    result = event_car(stock, market, 150, estimation_days=100, gap=10, pre=2, post=3)
    model = fit_market_model(stock[38:138], market[38:138])
    expected = cumulative_abnormal_return(model, stock[148:154], market[148:154])
    assert result == expected


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(n_days=100, event_day=50, estimation_days=60, gap=0, pre=1, post=1),  # too early
        dict(n_days=100, event_day=99, estimation_days=60, gap=0, pre=1, post=1),  # too late
        dict(n_days=100, event_day=100, estimation_days=60, gap=0, pre=0, post=0),
        dict(n_days=100, event_day=80, estimation_days=2, gap=0, pre=0, post=0),
        dict(n_days=100, event_day=80, estimation_days=60, gap=-1, pre=0, post=0),
    ],
)
def test_event_windows_rejects_bad_input(kwargs):
    n_days = kwargs.pop("n_days")
    event_day = kwargs.pop("event_day")
    with pytest.raises(ValueError):
        event_windows(n_days, event_day, **kwargs)


def test_bad_returns_are_rejected():
    with pytest.raises(ValueError):
        fit_market_model([0.1, 0.2], [0.1, 0.2])
    with pytest.raises(ValueError):
        fit_market_model([0.1, 0.2, 0.3], [0.1, 0.2])
    with pytest.raises(ValueError):
        fit_market_model([0.1, np.nan, 0.3], [0.1, 0.2, 0.3])
    with pytest.raises(ValueError):
        fit_market_model([0.1, 0.2, 0.3], [0.1, 0.1, 0.1])
    exact = fit_market_model([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    with pytest.raises(ValueError):
        cumulative_abnormal_return(exact, [4.0], [4.0])
