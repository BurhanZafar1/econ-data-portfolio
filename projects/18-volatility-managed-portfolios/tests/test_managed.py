import numpy as np
import pandas as pd
import pytest

from volman.managed import alpha_regression, managed_returns, realized_variance, sharpe_ratio


def month_ends(start, periods):
    return pd.date_range(start, periods=periods, freq="ME")


def test_realized_variance_by_hand():
    # January: 1, 2, 3. Mean 2, squared deviations 1, 0, 1, sum 2.
    # February: 0, 4. Mean 2, squared deviations 4, 4, sum 8.
    daily = pd.Series(
        [1.0, 2.0, 3.0, 0.0, 4.0],
        index=pd.to_datetime(["2001-01-02", "2001-01-03", "2001-01-04", "2001-02-01", "2001-02-02"]),
    )
    rv = realized_variance(daily, min_days=1)
    assert list(rv.index) == list(pd.to_datetime(["2001-01-31", "2001-02-28"]))
    assert rv.tolist() == pytest.approx([2.0, 8.0])
    # As an average over the days of the month: 2 / 3 and 8 / 2.
    assert realized_variance(daily, min_days=1, average=True).tolist() == pytest.approx([2 / 3, 4.0])


def test_realized_variance_drops_short_months_and_missing_days():
    days = pd.bdate_range("2001-01-01", "2001-02-28")
    daily = pd.Series(np.arange(len(days), dtype=float), index=days)
    daily[days >= "2001-02-08"] = np.nan  # February keeps five days
    rv = realized_variance(daily, min_days=10)
    assert rv.loc["2001-01-31"] > 0
    assert np.isnan(rv.loc["2001-02-28"])


def test_managed_returns_by_hand():
    # Realized variance 1, 4, 2, 1 in months 1 to 4; factor returns 9, 2, 8, 6.
    # Months 2 to 4 use the variance of the month before: 2/1, 8/4, 6/2 = 2, 2, 3.
    # Standard deviation of 2, 8, 6 is sqrt(28/3); of 2, 2, 3 is sqrt(1/3); c = sqrt(28).
    idx = month_ends("2001-01-31", 4)
    out = managed_returns(pd.Series([9.0, 2.0, 8.0, 6.0], index=idx), pd.Series([1.0, 4.0, 2.0, 1.0], index=idx))
    c = np.sqrt(28.0)
    assert list(out.index) == list(idx[1:])
    assert out.attrs["c"] == pytest.approx(c)
    assert out["weight"].tolist() == pytest.approx([c / 1, c / 4, c / 2])
    assert out["managed"].tolist() == pytest.approx([2 * c, 2 * c, 3 * c])
    assert out["managed"].std() == pytest.approx(out["f"].std())


def test_weight_uses_only_the_month_before():
    rng = np.random.default_rng(7)
    idx = month_ends("1990-01-31", 60)
    f = pd.Series(rng.normal(0.5, 4.0, 60), index=idx)
    rv = pd.Series(rng.uniform(5.0, 30.0, 60), index=idx)
    base = managed_returns(f, rv)
    # The variance of the last month is never used, so changing it changes nothing.
    changed = rv.copy()
    changed.iloc[-1] *= 10
    pd.testing.assert_frame_equal(base, managed_returns(f, changed))
    # The weight in each month, up to the constant, is one over the variance of the month before.
    ratio = base["weight"] * rv.shift(1).loc[base.index]
    assert ratio.to_numpy() == pytest.approx(np.full(len(base), base.attrs["c"]))


def test_sample_dates_and_scale_are_set_on_the_sample():
    rng = np.random.default_rng(8)
    idx = month_ends("1990-01-31", 120)
    f = pd.Series(rng.normal(0.5, 4.0, 120), index=idx)
    rv = pd.Series(rng.uniform(5.0, 30.0, 120), index=idx)
    out = managed_returns(f, rv, start="1992-01-31", end="1995-12-31")
    assert out.index[0] == pd.Timestamp("1992-01-31") and out.index[-1] == pd.Timestamp("1995-12-31")
    assert out["managed"].std() == pytest.approx(out["f"].std())


def test_zero_variance_raises():
    idx = month_ends("2001-01-31", 3)
    with pytest.raises(ValueError):
        managed_returns(pd.Series([1.0, 2.0, 3.0], index=idx), pd.Series([0.0, 1.0, 1.0], index=idx))


def test_alpha_regression_exact_line():
    # managed = 0.25 + 0.5 f exactly: alpha is 12 * 0.25 = 3 a year, beta 0.5, no residual.
    idx = month_ends("2001-01-31", 24)
    f = pd.Series(np.linspace(-3, 4, 24), index=idx)
    fit = alpha_regression(0.25 + 0.5 * f, f)
    assert fit["alpha"] == pytest.approx(3.0)
    assert fit["beta"] == pytest.approx(0.5)
    assert fit["r2"] == pytest.approx(1.0)
    assert fit["rmse"] == pytest.approx(0.0, abs=1e-9)
    assert fit["n"] == 24


def test_alpha_regression_by_hand():
    # f = 1, 2, 3, 4 and managed = 3, 5, 8, 8, the worked example of project 16:
    # slope 1.8, intercept 1.5, residual sum of squares 1.8 on 2 degrees of freedom.
    # With annualize=1 nothing is rescaled.
    idx = month_ends("2001-01-31", 4)
    fit = alpha_regression(pd.Series([3.0, 5.0, 8.0, 8.0], index=idx), pd.Series([1.0, 2.0, 3.0, 4.0], index=idx),
                           annualize=1.0)
    assert fit["alpha"] == pytest.approx(1.5)
    assert fit["beta"] == pytest.approx(1.8)
    assert fit["rmse"] == pytest.approx(np.sqrt(0.9))
    # Scaling both series by 12 scales the alpha and the RMSE by 12 and leaves the slope alone.
    scaled = alpha_regression(pd.Series([3.0, 5.0, 8.0, 8.0], index=idx), pd.Series([1.0, 2.0, 3.0, 4.0], index=idx))
    assert scaled["alpha"] == pytest.approx(18.0)
    assert scaled["beta"] == pytest.approx(1.8)
    assert scaled["rmse"] == pytest.approx(12 * np.sqrt(0.9))


def test_sharpe_ratio_by_hand():
    # mean 1, standard deviation 1 (values 0, 1, 2): sqrt(12) a year.
    assert sharpe_ratio(pd.Series([0.0, 1.0, 2.0])) == pytest.approx(np.sqrt(12.0))


def simulate(seed, months, persistent_vol, days=21):
    """Daily returns with a mean that does not depend on volatility.

    Monthly volatility is either constant or follows a persistent log AR(1). The mean
    daily return is the same in every month, so the reward for risk falls when
    volatility is high, which is the case in which scaling by lagged variance earns
    a positive alpha.
    """
    rng = np.random.default_rng(seed)
    log_vol = np.zeros(months)
    if persistent_vol:
        for t in range(1, months):
            log_vol[t] = 0.9 * log_vol[t - 1] + rng.normal(0, 0.25)
    vol = 1.0 * np.exp(log_vol)
    daily = 0.03 + vol[:, None] * rng.normal(size=(months, days))
    idx = month_ends("1950-01-31", months)
    day_index = pd.DatetimeIndex([m.replace(day=1) + pd.Timedelta(days=d) for m in idx for d in range(days)])
    daily_series = pd.Series(daily.ravel(), index=day_index)
    monthly = pd.Series(daily.sum(axis=1), index=idx)
    return monthly, daily_series


def test_no_alpha_when_volatility_is_constant():
    # With constant volatility the weight is noise, and the mean alpha over many
    # samples should be near zero.
    alphas = []
    for seed in range(60):
        monthly, daily = simulate(seed, 600, persistent_vol=False)
        out = managed_returns(monthly, realized_variance(daily))
        alphas.append(alpha_regression(out["managed"], out["f"])["alpha"])
    alphas = np.array(alphas)
    assert abs(alphas.mean()) < 3 * alphas.std(ddof=1) / np.sqrt(len(alphas))


def test_positive_alpha_when_volatility_persists_and_the_mean_does_not_move():
    alphas = []
    for seed in range(60):
        monthly, daily = simulate(1000 + seed, 600, persistent_vol=True)
        out = managed_returns(monthly, realized_variance(daily))
        alphas.append(alpha_regression(out["managed"], out["f"])["alpha"])
    alphas = np.array(alphas)
    assert alphas.mean() > 3 * alphas.std(ddof=1) / np.sqrt(len(alphas))
    assert (alphas > 0).mean() > 0.8
