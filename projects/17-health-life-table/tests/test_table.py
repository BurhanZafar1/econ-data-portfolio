"""Known answer tests for the life table functions. No data files are read here."""

import numpy as np
import pytest

from life_table.table import COLUMNS, abridged_life_table, implied_ax, who_ax

AGES = [0, 1, 5, 10, 15]


def test_three_group_table_worked_by_hand():
    # Ages 0, 1 and 2+, radix 1,000, rates 0.1, 0.05 and 0.25, ax 0.5 and 0.5.
    # q0 = 0.1 / 1.05 = 2/21, q1 = 0.05 / 1.025 = 2/41.
    table = abridged_life_table([0, 1, 2], [0.1, 0.05, 0.25], ax=[0.5, 0.5, np.nan], radix=1000)
    l1 = 1000 * 19 / 21
    l2 = l1 * 39 / 41
    L0, L1, L2 = (1000 + l1) / 2, (l1 + l2) / 2, l2 / 0.25
    assert table["qx"].tolist() == pytest.approx([2 / 21, 2 / 41, 1.0])
    assert table["lx"].tolist() == pytest.approx([1000, l1, l2])
    assert table["dx"].tolist() == pytest.approx([1000 - l1, l1 - l2, l2])
    assert table["Lx"].tolist() == pytest.approx([L0, L1, L2])
    assert table["Tx"].tolist() == pytest.approx([L0 + L1 + L2, L1 + L2, L2])
    assert table["ex"].iloc[0] == pytest.approx((L0 + L1 + L2) / 1000)
    assert table["ex"].iloc[2] == pytest.approx(4.0)
    assert list(table.columns) == COLUMNS


def test_constant_hazard_gives_life_expectancy_of_one_over_the_rate():
    # With a constant force of mortality m, survival is exp(-m x), the expectation of
    # life is 1 / m at every age, and ax = 1/m - n / (exp(n m) - 1) in a group of width n.
    m = 0.02
    ages = np.array([0, 1, 5, 10, 20, 40, 80])
    n = np.diff(ages)
    ax = np.append(1 / m - n / np.expm1(n * m), np.nan)
    table = abridged_life_table(ages, np.full(len(ages), m), ax=ax, radix=1.0)
    assert table["lx"].to_numpy() == pytest.approx(np.exp(-m * ages), rel=1e-12)
    assert table["ex"].to_numpy() == pytest.approx(np.full(len(ages), 1 / m), rel=1e-12)


def test_deaths_sum_to_the_radix_and_person_years_sum_to_T0():
    table = abridged_life_table(AGES, [0.03, 0.002, 0.0005, 0.0004, 0.02])
    assert table["dx"].sum() == pytest.approx(100_000)
    assert table["Lx"].sum() == pytest.approx(table["Tx"].iloc[0])
    assert np.all(np.diff(table["lx"]) < 0)
    assert np.all(np.diff(table["Tx"]) < 0)


def test_radix_scales_counts_and_leaves_rates_and_expectations_alone():
    mx = [0.03, 0.002, 0.0005, 0.0004, 0.02]
    a = abridged_life_table(AGES, mx, radix=100_000)
    b = abridged_life_table(AGES, mx, radix=1)
    for column in ["lx", "dx", "Lx", "Tx"]:
        assert a[column].to_numpy() == pytest.approx(100_000 * b[column].to_numpy())
    for column in ["qx", "ex"]:
        assert a[column].to_numpy() == pytest.approx(b[column].to_numpy())


def test_life_table_death_rate_is_recovered_from_dx_over_Lx():
    mx = np.array([0.03, 0.002, 0.0005, 0.0004, 0.02])
    table = abridged_life_table(AGES, mx)
    assert (table["dx"] / table["Lx"]).to_numpy() == pytest.approx(mx, rel=1e-12)


def test_implied_ax_recovers_the_ax_that_built_the_table():
    ax = np.array([0.2, 1.5, 2.4, 2.7, np.nan])
    table = abridged_life_table(AGES, [0.03, 0.002, 0.0005, 0.0004, 0.02], ax=ax)
    back = implied_ax(table["age"], table["lx"], table["dx"], table["Lx"])
    assert back[:-1] == pytest.approx(ax[:-1], abs=1e-6)
    assert back[-1] == pytest.approx(1 / 0.02)


def test_open_ex_replaces_the_one_over_m_closing_rule():
    mx = [0.03, 0.002, 0.0005, 0.0004, 0.02]
    default = abridged_life_table(AGES, mx)
    given = abridged_life_table(AGES, mx, open_ex=40.0)
    assert default["ex"].iloc[-1] == pytest.approx(50.0)
    assert given["ex"].iloc[-1] == pytest.approx(40.0)
    # Life expectancy at birth falls by the ten years times the share who reach age 15.
    share = default["lx"].iloc[-1] / 100_000
    assert default["ex"].iloc[0] - given["ex"].iloc[0] == pytest.approx(10.0 * share)
    assert given["lx"].to_numpy() == pytest.approx(default["lx"].to_numpy())


def test_higher_death_rate_in_any_group_lowers_life_expectancy_at_birth():
    mx = np.array([0.03, 0.002, 0.0005, 0.0004, 0.02])
    base = abridged_life_table(AGES, mx)["ex"].iloc[0]
    for i in range(len(mx)):
        bumped = mx.copy()
        bumped[i] *= 1.1
        assert abridged_life_table(AGES, bumped)["ex"].iloc[0] < base


def test_who_ax_values():
    ax = who_ax([0, 1, 5, 10, 85])
    assert ax[:4].tolist() == [0.1, 1.6, 2.5, 37.5]
    assert np.isnan(ax[4])
    # Groups that are not the standard infant and 1 to 4 groups get half their width.
    assert who_ax([0, 5, 10])[:2].tolist() == [2.5, 2.5]


@pytest.mark.parametrize(
    "ages, mx, kwargs",
    [
        ([1, 5, 10], [0.01, 0.01, 0.01], {}),
        ([0, 5, 5], [0.01, 0.01, 0.01], {}),
        ([0], [0.01], {}),
        ([0, 1, 5], [0.01, 0.01], {}),
        ([0, 1, 5], [0.01, -0.01, 0.01], {}),
        ([0, 1, 5], [0.01, 0.0, 0.01], {}),
        ([0, 1, 5], [0.01, np.nan, 0.01], {}),
        ([0, 1, 5], [0.01, 0.01, 0.01], {"ax": [0.1, 5.0, np.nan]}),
        ([0, 1, 5], [0.01, 0.01, 0.01], {"ax": [0.1, 1.6]}),
        ([0, 1, 5], [0.01, 0.01, 0.01], {"radix": 0}),
        ([0, 1, 5], [0.01, 0.01, 0.01], {"open_ex": -1}),
        ([0, 1, 5], [3.0, 0.01, 0.01], {"ax": [0.9, 1.6, np.nan]}),
    ],
)
def test_bad_inputs_are_refused(ages, mx, kwargs):
    with pytest.raises(ValueError):
        abridged_life_table(ages, mx, **kwargs)
