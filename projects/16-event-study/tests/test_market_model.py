import numpy as np
import pytest
import statsmodels.api as sm

from event_study.market_model import (
    MarketModel,
    abnormal_returns,
    car_variance,
    event_test,
    fit_market_model,
    windows,
)


def test_fit_by_hand():
    # market 1, 2, 3, 4 and stock 3, 5, 8, 8, in any unit.
    # market mean 2.5, sum of squares 5. Cross products: (-1.5)(-3) + (-0.5)(-1) + (0.5)(2) + (1.5)(2) = 9.
    # beta = 9 / 5 = 1.8, alpha = 6 - 1.8 * 2.5 = 1.5.
    # Fitted 3.3, 5.1, 6.9, 8.7; residuals -0.3, -0.1, 1.1, -0.7; sum of squares 1.8; sigma = sqrt(1.8 / 2).
    model = fit_market_model([3, 5, 8, 8], [1, 2, 3, 4])
    assert model.beta == pytest.approx(1.8)
    assert model.alpha == pytest.approx(1.5)
    assert model.sigma == pytest.approx(np.sqrt(0.9))
    assert model.n == 4 and model.dof == 2
    assert model.market_mean == pytest.approx(2.5)
    assert model.market_ss == pytest.approx(5.0)


def test_fit_recovers_exact_line_and_injected_abnormal_return():
    rng = np.random.default_rng(1)
    market = rng.normal(0, 0.01, 300)
    stock = 0.0002 + 1.3 * market
    stock[280] += 0.05
    model = fit_market_model(stock[:250], market[:250])
    assert model.alpha == pytest.approx(0.0002)
    assert model.beta == pytest.approx(1.3)
    assert model.sigma == pytest.approx(0.0, abs=1e-12)
    ar = abnormal_returns(stock[270:290], market[270:290], model)
    expected = np.zeros(20)
    expected[10] = 0.05
    assert ar == pytest.approx(expected, abs=1e-12)


def test_fit_matches_statsmodels():
    rng = np.random.default_rng(2)
    market = rng.normal(0.0004, 0.01, 250)
    stock = 0.0001 + 0.8 * market + rng.normal(0, 0.02, 250)
    model = fit_market_model(stock, market)
    ols = sm.OLS(stock, sm.add_constant(market)).fit()
    assert model.alpha == pytest.approx(ols.params[0])
    assert model.beta == pytest.approx(ols.params[1])
    assert model.sigma == pytest.approx(np.sqrt(ols.scale))


def test_car_variance_matches_matrix_formula():
    # Campbell, Lo and MacKinlay (4.4.9) and (4.4.13): V = sigma^2 [I + X* (X'X)^-1 X*'] and Var(CAR) = g'Vg with g a vector of ones.
    rng = np.random.default_rng(3)
    market = rng.normal(0.0004, 0.01, 120)
    stock = 1.1 * market + rng.normal(0, 0.02, 120)
    model = fit_market_model(stock, market)
    event_market = rng.normal(0.0004, 0.01, 5)
    x = np.column_stack([np.ones(120), market])
    x_star = np.column_stack([np.ones(5), event_market])
    v = model.sigma**2 * (np.eye(5) + x_star @ np.linalg.inv(x.T @ x) @ x_star.T)
    assert car_variance(event_market, model) == pytest.approx(np.ones(5) @ v @ np.ones(5))


def test_one_day_variance_matches_statsmodels_prediction_error():
    rng = np.random.default_rng(4)
    market = rng.normal(0, 0.01, 60)
    stock = 0.9 * market + rng.normal(0, 0.015, 60)
    model = fit_market_model(stock, market)
    ols = sm.OLS(stock, sm.add_constant(market)).fit()
    frame = ols.get_prediction(np.array([[1.0, 0.03]])).summary_frame()
    # Standard error of the prediction error for a new observation: the error in the fitted mean plus the residual variance.
    se_obs = np.sqrt(frame["mean_se"].iloc[0] ** 2 + ols.scale)
    assert np.sqrt(car_variance([0.03], model)) == pytest.approx(se_obs)


def test_event_test_by_hand():
    # sigma 0.02, n 100, market mean 0, market sum of squares 0.01.
    # Event window of 2 days with market returns 0.01 and 0.01, stock returns 0.05 and 0.01.
    # Abnormal returns: 0.05 - 0.001 - 0.01 = 0.039 and 0.01 - 0.001 - 0.01 = -0.001, CAR 0.038.
    # Variance: 0.0004 * (2 + 4 / 100 + 0.02^2 / 0.01) = 0.0004 * 2.08 = 0.000832.
    model = MarketModel(alpha=0.001, beta=1.0, sigma=0.02, n=100, market_mean=0.0, market_ss=0.01)
    result = event_test([0.05, 0.01], [0.01, 0.01], model)
    assert result.car == pytest.approx(0.038)
    assert result.se == pytest.approx(np.sqrt(0.000832))
    assert result.t == pytest.approx(0.038 / np.sqrt(0.000832))
    assert result.scar == result.t
    assert result.dof == 98
    # Two sided p for t = 1.3174 with 98 degrees of freedom, from scipy, between 0.18 and 0.20.
    assert 0.18 < result.p < 0.20


def test_windows():
    est, evt = windows(event_pos=300, n_obs=400, estimation=250, gap=10, pre=1, post=2)
    assert (evt.start, evt.stop) == (299, 303)
    assert (est.start, est.stop) == (39, 289)
    assert est.stop - est.start == 250
    with pytest.raises(ValueError, match="not enough history"):
        windows(event_pos=200, n_obs=400)
    with pytest.raises(ValueError, match="past the end"):
        windows(event_pos=399, n_obs=400)


def test_bad_input_is_refused():
    with pytest.raises(ValueError, match="same length"):
        fit_market_model([0.1, 0.2, 0.3], [0.1, 0.2])
    with pytest.raises(ValueError, match="missing"):
        fit_market_model([0.1, np.nan, 0.3], [0.1, 0.2, 0.3])
    with pytest.raises(ValueError, match="does not vary"):
        fit_market_model([0.1, 0.2, 0.3], [0.1, 0.1, 0.1])
    with pytest.raises(ValueError, match="at least 3"):
        fit_market_model([0.1, 0.2], [0.1, 0.2])
    model = fit_market_model([3, 5, 8, 8], [1, 2, 3, 4])
    with pytest.raises(ValueError, match="empty"):
        car_variance([], model)
