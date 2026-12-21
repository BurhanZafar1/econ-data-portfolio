"""Known answer tests for the lag length comparison."""

import pandas as pd
import pytest
from scipy import stats

from deposit_beta.lag_sensitivity import asymmetry_by_lag, lag_comparison, lag_range, parameters


def pass_through() -> pd.DataFrame:
    rows = [
        # product, sample, max_lag, nobs, beta_up, se_up, beta_down, se_down, asym_diff, asym_p
        ("cd", "main", 3, 66, 0.30, 0.02, 0.20, 0.10, 0.10, 0.04),
        ("cd", "main", 6, 66, 0.32, 0.04, 0.26, 0.10, 0.06, 0.30),
        ("savings", "main", 3, 66, 0.08, 0.01, 0.05, 0.02, 0.03, 0.20),
        ("savings", "main", 6, 66, 0.07, 0.01, 0.06, 0.02, 0.01, 0.60),
        ("cd", "pooled", 3, 200, 0.35, 0.02, 0.10, 0.02, 0.25, 0.001),
    ]
    columns = ["product", "sample", "max_lag", "nobs", "beta_up", "se_up", "beta_down", "se_down", "asym_diff", "asym_p"]
    return pd.DataFrame(rows, columns=columns)


def cycles() -> pd.DataFrame:
    rows = [
        ("hikes", "hike", "cd", 0.33, 0.31),
        ("hikes", "hike", "savings", 0.08, 0.07),
        ("cuts", "cut", "cd", 0.08, 0.14),
        ("cuts", "cut", "savings", 0.05, 0.04),
    ]
    return pd.DataFrame(rows, columns=["cycle", "direction", "product", "beta", "beta_at_last_move"])


def comparison() -> pd.DataFrame:
    return lag_comparison(pass_through(), cycles(), "main", "hikes", "cuts")


def test_parameters_counts_constant_and_both_signs():
    assert parameters(0) == 3
    assert parameters(3) == 9
    assert parameters(6) == 15
    assert parameters(9) == 21
    with pytest.raises(ValueError):
        parameters(-1)


def test_comparison_has_one_row_per_product_lag_and_direction():
    table = comparison()
    assert len(table) == 2 * 2 * 2  # the pooled sample is left out
    assert not table.duplicated(["product", "max_lag", "direction"]).any()


def test_gap_and_gap_in_se_by_hand():
    row = comparison().set_index(["product", "max_lag", "direction"]).loc[("cd", 3, "up")]
    assert row["gap"] == pytest.approx(0.30 - 0.33)
    assert row["gap_in_se"] == pytest.approx(-1.5)
    assert row["gap_last_move"] == pytest.approx(0.30 - 0.31)
    assert row["gap_last_move_in_se"] == pytest.approx(-0.5)
    down = comparison().set_index(["product", "max_lag", "direction"]).loc[("cd", 6, "down")]
    assert down["cycle"] == "cuts"
    assert down["gap"] == pytest.approx(0.26 - 0.08)
    assert down["gap_in_se"] == pytest.approx(1.8)


def test_interval_uses_t_with_nobs_minus_parameters():
    row = comparison().set_index(["product", "max_lag", "direction"]).loc[("cd", 6, "up")]
    assert row["dof"] == 66 - 15
    critical = stats.t.ppf(0.975, 51)
    assert critical == pytest.approx(2.0076, abs=1e-4)  # published t table value for 51 df
    assert row["ci_low"] == pytest.approx(0.32 - critical * 0.04)
    assert row["ci_high"] == pytest.approx(0.32 + critical * 0.04)


def test_range_by_hand_and_inside_flags():
    table = lag_range(comparison()).set_index(["product", "direction"])
    cd_up = table.loc[("cd", "up")]
    assert cd_up["range"] == pytest.approx(0.02)
    assert cd_up["range_in_se"] == pytest.approx(1.0)  # 0.02 over the smaller standard error 0.02
    assert cd_up["largest_abs_gap"] == pytest.approx(0.03)
    assert cd_up["lags"] == "3 6"
    # 0.33 is inside 0.30 +/- 2.003 * 0.02 at three lags and inside 0.32 +/- 2.008 * 0.04 at six.
    assert cd_up["inside_all"]
    cd_down = table.loc[("cd", "down")]
    assert cd_down["range"] == pytest.approx(0.06)
    assert cd_down["inside_all"]  # 0.08 is above 0.26 - 2.008 * 0.10 = 0.059
    savings_up = table.loc[("savings", "up")]
    assert savings_up["inside_all"]
    assert savings_up["inside_all_last_move"]


def test_inside_flag_is_false_when_the_cycle_beta_is_outside_one_interval():
    tight = pass_through()
    tight.loc[(tight["product"] == "cd") & (tight["max_lag"] == 3), "se_up"] = 0.01
    table = lag_range(lag_comparison(tight, cycles(), "main", "hikes", "cuts")).set_index(["product", "direction"])
    assert not table.loc[("cd", "up"), "inside_all"]  # 0.33 is three standard errors above 0.30
    assert table.loc[("cd", "up"), "inside_all_last_move"]  # 0.31 is one standard error above


def test_asymmetry_verdicts():
    table = asymmetry_by_lag(pass_through(), "main").set_index("product")
    assert table.loc["cd", "p_lag_3"] == pytest.approx(0.04)
    assert table.loc["cd", "diff_lag_6"] == pytest.approx(0.06)
    assert not table.loc["cd", "verdicts_agree"]  # significant with three lags, not with six
    assert table.loc["savings", "verdicts_agree"]  # never significant, same sign
    assert list(table.index) == ["cd", "savings"]  # order of the input is kept


def test_asymmetry_sign_change_is_a_disagreement():
    flipped = pass_through()
    flipped.loc[(flipped["product"] == "savings") & (flipped["max_lag"] == 6), "asym_diff"] = -0.01
    table = asymmetry_by_lag(flipped, "main").set_index("product")
    assert not table.loc["savings", "verdicts_agree"]


def test_bad_inputs_are_refused():
    with pytest.raises(ValueError, match="no rows for sample"):
        lag_comparison(pass_through(), cycles(), "missing", "hikes", "cuts")
    with pytest.raises(ValueError, match="no cycle named"):
        lag_comparison(pass_through(), cycles(), "main", "missing", "cuts")
    with pytest.raises(ValueError, match="is not a hike cycle"):
        lag_comparison(pass_through(), cycles(), "main", "cuts", "cuts")
    doubled = pd.concat([pass_through(), pass_through().iloc[[0]]])
    with pytest.raises(ValueError, match="appears twice"):
        lag_comparison(doubled, cycles(), "main", "hikes", "cuts")
    uneven = pass_through().drop(index=3)
    with pytest.raises(ValueError, match="same lag lengths"):
        lag_comparison(uneven, cycles(), "main", "hikes", "cuts")
    short = pass_through().assign(nobs=9)
    with pytest.raises(ValueError, match="degrees of freedom"):
        lag_comparison(short, cycles(), "main", "hikes", "cuts")
    no_savings = cycles()[cycles()["product"] != "savings"]
    with pytest.raises(ValueError, match="is missing from"):
        lag_comparison(pass_through(), no_savings, "main", "hikes", "cuts")
    with pytest.raises(ValueError, match="level"):
        asymmetry_by_lag(pass_through(), "main", level=1.5)
