from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from life_table.arriaga import arriaga, arriaga_symmetric
from life_table.table import abridged_life_table
from life_table.who import KEYS, load_who

ROOT = Path(__file__).resolve().parents[1]
AGES = [0, 1, 5, 10, 20, 40, 60, 80]


def random_table(seed, radix=100_000.0):
    rng = np.random.default_rng(seed)
    mx = rng.uniform(0.0005, 0.08, len(AGES))
    return abridged_life_table(AGES, mx, radix=radix)


def e0(table):
    return float(table["ex"].iloc[0])


def test_hand_worked_two_group_example():
    # Ages 0 to 9 and 10 and over, radix 1, ax = 5 in the closed group.
    # Table 1: rate 0.02, expectation of life at 10 of 20 years.
    #   q = 0.2 / 1.1 = 2/11, l10 = 9/11, L0 = 10 * 9/11 + 5 * 2/11 = 100/11, e0 = 280/11.
    # Table 2: rate 0.01, expectation of life at 10 of 25 years.
    #   q = 0.1 / 1.05 = 2/21, l10 = 19/21, L0 = 200/21, T10 = 475/21, e0 = 675/21.
    # Age 0: direct = 200/21 - 100/11 = 100/231,
    #        indirect = 475/21 * (1 - (9/11) / (19/21)) = 500/231.
    # Age 10: 9/11 * (25 - 20) = 945/231. Total 1545/231 = 675/21 - 280/11.
    t1 = abridged_life_table([0, 10], [0.02, 0.05], ax=[5, 0], radix=1.0, open_ex=20.0)
    t2 = abridged_life_table([0, 10], [0.01, 0.04], ax=[5, 0], radix=1.0, open_ex=25.0)
    out = arriaga(t1, t2)
    assert out["direct"].tolist() == pytest.approx([float(F(100, 231)), float(F(945, 231))], rel=1e-12)
    assert out["indirect"].tolist() == pytest.approx([float(F(500, 231)), 0.0], abs=1e-12)
    assert out["contribution"].sum() == pytest.approx(float(F(675, 21) - F(280, 11)), rel=1e-12)


@pytest.mark.parametrize("seed", range(10))
def test_contributions_add_up_to_the_change_in_e0(seed):
    t1, t2 = random_table(seed), random_table(seed + 100)
    out = arriaga(t1, t2)
    assert out["contribution"].sum() == pytest.approx(e0(t2) - e0(t1), abs=1e-10)
    assert np.allclose(out["contribution"], out["direct"] + out["indirect"])


def test_identical_tables_give_zero_everywhere():
    t = random_table(3)
    assert np.allclose(arriaga(t, t)[["direct", "indirect", "contribution"]], 0.0, atol=1e-12)


@pytest.mark.parametrize("changed", range(len(AGES)))
def test_a_change_in_one_age_group_is_attributed_to_that_group_only(changed):
    rng = np.random.default_rng(7)
    mx1 = rng.uniform(0.001, 0.05, len(AGES))
    mx2 = mx1.copy()
    mx2[changed] *= 0.6
    t1, t2 = abridged_life_table(AGES, mx1), abridged_life_table(AGES, mx2)
    out = arriaga(t1, t2)
    others = np.delete(out["contribution"].to_numpy(), changed)
    assert np.allclose(others, 0.0, atol=1e-10)
    assert out["contribution"].iloc[changed] == pytest.approx(e0(t2) - e0(t1), abs=1e-10)
    assert out["contribution"].iloc[changed] > 0


def test_lower_death_rates_at_every_age_give_positive_contributions():
    t1 = random_table(11)
    t2 = abridged_life_table(AGES, t1["mx"] * 0.8)
    assert (arriaga(t1, t2)["contribution"] > 0).all()


def test_the_radix_does_not_matter():
    a = arriaga(random_table(1), random_table(2))
    b = arriaga(random_table(1, radix=1.0), random_table(2, radix=5_000.0))
    assert np.allclose(a[["direct", "indirect"]], b[["direct", "indirect"]], atol=1e-10)


def test_row_order_does_not_matter():
    t1, t2 = random_table(1), random_table(2)
    shuffled = t1.sample(frac=1.0, random_state=0)
    assert np.allclose(arriaga(shuffled, t2)["contribution"], arriaga(t1, t2)["contribution"])


def test_the_two_directions_differ_but_both_add_up():
    t1, t2 = random_table(5), random_table(6)
    sym = arriaga_symmetric(t1, t2)
    change = e0(t2) - e0(t1)
    for col in ["forward", "reverse", "contribution"]:
        assert sym[col].sum() == pytest.approx(change, abs=1e-10)
    assert not np.allclose(sym["forward"], sym["reverse"], atol=1e-6)
    assert np.allclose(sym["contribution"], (sym["forward"] + sym["reverse"]) / 2)


def test_symmetric_version_changes_sign_when_the_tables_are_swapped():
    t1, t2 = random_table(5), random_table(6)
    a, b = arriaga_symmetric(t1, t2), arriaga_symmetric(t2, t1)
    assert np.allclose(a["contribution"], -b["contribution"], atol=1e-12)


def test_different_age_groups_are_rejected():
    t1 = random_table(1)
    t2 = abridged_life_table([0, 1, 5, 10, 20, 40, 60, 85], t1["mx"])
    with pytest.raises(ValueError, match="same age groups"):
        arriaga(t1, t2)
    with pytest.raises(ValueError, match="same age groups"):
        arriaga(t1, t1.iloc[:-1])


def test_missing_columns_and_missing_values_are_rejected():
    t = random_table(1)
    with pytest.raises(ValueError, match="missing columns"):
        arriaga(t.drop(columns="Tx"), t)
    bad = t.copy()
    bad.loc[2, "Lx"] = np.nan
    with pytest.raises(ValueError, match="missing values"):
        arriaga(t, bad)


WHO = load_who(ROOT / "data" / "raw" / "who_gho_life_tables.csv")
PAIRS = sorted({(c, s) for c, _, s in WHO[KEYS].drop_duplicates().itertuples(index=False)})


@pytest.mark.parametrize("country,sex", PAIRS)
def test_who_2000_to_2019_adds_up_to_the_published_change(country, sex):
    one = WHO[(WHO.country == country) & (WHO.sex == sex)]
    t1, t2 = one[one.year == 2000], one[one.year == 2019]
    published_change = t2["ex"].iloc[0] - t1["ex"].iloc[0]
    assert arriaga(t1, t2)["contribution"].sum() == pytest.approx(published_change, abs=1e-6)
    assert arriaga_symmetric(t1, t2)["contribution"].sum() == pytest.approx(published_change, abs=1e-6)
