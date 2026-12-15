import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from beef_spread.passthrough import (
    cent_changes,
    cents_pass_through,
    cumulative_response,
    estimate_pass_through,
    lag_design,
    log_changes,
    newey_west_lags,
    ols_hac,
    pass_through_table,
)

UP = [0.30, 0.20, 0.10]
DOWN = [0.10, 0.10, 0.05]


def simulated(noise: float, n: int = 400, seed: int = 7) -> pd.DataFrame:
    """Retail changes built from known up and down lag coefficients."""
    rng = np.random.default_rng(seed)
    index = pd.period_range("1980-01", periods=n, freq="M")
    d_farm = pd.Series(rng.normal(0, 0.04, n), index=index)
    design = lag_design(d_farm, 2)
    y = 0.001 + design[[f"up_{k}" for k in range(3)]].to_numpy() @ np.array(UP)
    y = y + design[[f"down_{k}" for k in range(3)]].to_numpy() @ np.array(DOWN)
    y = y + rng.normal(0, noise, n)
    return pd.DataFrame({"d_retail": y, "d_farm": d_farm})


def all_months(changes):
    return pd.Series(True, index=changes.index)


def test_exact_recovery_without_noise():
    changes = simulated(noise=0.0)
    result = estimate_pass_through(changes, all_months(changes), "sim", 2)
    assert result.nobs == 398  # two months lost to the lags
    assert np.allclose(result.up_lags, UP, atol=1e-10)
    assert np.allclose(result.down_lags, DOWN, atol=1e-10)
    assert result.long_run_up == pytest.approx(0.60, abs=1e-10)
    assert result.long_run_down == pytest.approx(0.25, abs=1e-10)
    assert result.asym_diff == pytest.approx(0.35, abs=1e-10)
    assert result.r_squared == pytest.approx(1.0)


def test_asymmetry_found_with_noise_and_not_found_when_absent():
    changes = simulated(noise=0.005)
    result = estimate_pass_through(changes, all_months(changes), "sim", 2)
    assert result.asym_p < 0.01
    assert abs(result.long_run_up - 0.60) < 3 * result.se_up
    symmetric = simulated(noise=0.005)
    symmetric["d_retail"] = 0.4 * symmetric["d_farm"] + np.random.default_rng(1).normal(0, 0.005, len(symmetric))
    result = estimate_pass_through(symmetric, all_months(symmetric), "sim", 2)
    assert result.asym_p > 0.05
    assert result.same_month_up == pytest.approx(0.4, abs=0.05)


def test_hac_matches_statsmodels():
    changes = simulated(noise=0.01)
    design = lag_design(changes["d_farm"], 2)
    frame = design.assign(y=changes["d_retail"]).dropna()
    x = np.column_stack([np.ones(len(frame)), frame[design.columns].to_numpy()])
    ours = ols_hac(frame["y"].to_numpy(), x, ("const", *design.columns), lags=4)
    theirs = sm.OLS(frame["y"].to_numpy(), x).fit(cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": True})
    assert np.allclose(ours.params, theirs.params)
    assert np.allclose(np.sqrt(np.diag(ours.cov)), theirs.bse)
    assert ours.r_squared == pytest.approx(theirs.rsquared)


def test_newey_west_lags():
    assert newey_west_lags(100) == 4
    assert newey_west_lags(676) == 6


def test_lag_design_by_hand():
    d = pd.Series([0.1, -0.2, 0.3], index=pd.period_range("2000-01", periods=3, freq="M"))
    design = lag_design(d, 1)
    assert list(design["up_0"]) == [0.1, 0.0, 0.3]
    assert list(design["down_0"]) == [0.0, -0.2, 0.0]
    assert np.isnan(design["up_1"].iloc[0]) and list(design["up_1"].iloc[1:]) == [0.1, 0.0]
    assert np.allclose(design["up_0"] + design["down_0"], d)


def test_sample_mask_keeps_lags_from_before_the_sample():
    changes = simulated(noise=0.0)
    late = pd.Series(changes.index >= pd.Period("1990-01", freq="M"), index=changes.index)
    result = estimate_pass_through(changes, late, "late", 2)
    assert result.nobs == int(late.sum())  # no month lost: the lags reach back before 1990
    assert np.allclose(result.up_lags, UP, atol=1e-10)


def test_cumulative_response():
    changes = simulated(noise=0.005)
    result = estimate_pass_through(changes, all_months(changes), "sim", 2)
    response = cumulative_response(result)
    assert list(response["months_after"]) == [0, 1, 2]
    assert np.allclose(response["up"], np.cumsum(result.up_lags))
    assert np.allclose(response["down"], np.cumsum(result.down_lags))
    last = response.iloc[-1]
    assert last["up"] == pytest.approx(result.long_run_up)
    assert last["se_up"] == pytest.approx(result.se_up)
    assert last["diff_p"] == pytest.approx(result.asym_p)
    assert response["up"].iloc[0] == pytest.approx(result.same_month_up)


def test_changes_by_hand():
    panel = pd.DataFrame(
        {"retail": [100.0, 110.0], "net_farm": [50.0, 45.0]}, index=pd.period_range("2000-01", periods=2, freq="M")
    )
    logs = log_changes(panel)
    assert logs["d_retail"].iloc[1] == pytest.approx(np.log(1.1))
    assert logs["d_farm"].iloc[1] == pytest.approx(np.log(0.9))
    cents = cent_changes(panel)
    assert cents["d_retail"].iloc[1] == 10 and cents["d_farm"].iloc[1] == -5


def test_cents_pass_through():
    # Farm value is half of retail: a 1 percent farm rise is 0.5 percent of retail in cents,
    # so an elasticity of 0.5 is one cent for one cent.
    assert cents_pass_through(0.5, 0.5) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        cents_pass_through(0.5, 0.0)


def test_table_drops_lag_columns():
    changes = simulated(noise=0.005)
    table = pass_through_table([estimate_pass_through(changes, all_months(changes), "sim", 2)])
    assert "up_lags" not in table.columns and "fit" not in table.columns
    assert table.loc[0, "nobs"] == 398
