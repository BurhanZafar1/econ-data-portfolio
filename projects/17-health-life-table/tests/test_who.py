"""Known answer tests against the published WHO life tables in data/raw/."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from life_table.table import abridged_life_table, implied_ax, who_ax
from life_table.who import KEYS, compare_all, infant_ax_by_country, load_who

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
DATA = load_who(RAW / "who_gho_life_tables.csv")
TABLES = [(key, group.reset_index(drop=True)) for key, group in DATA.groupby(KEYS)]
IDS = ["-".join(str(k) for k in key) for key, _ in TABLES]
INFANT_AX = {"USA": 0.1, "JPN": 0.1, "PAK": 0.3}


def test_extract_has_18_tables_of_19_age_groups():
    assert len(TABLES) == 18
    expected = [0, 1] + list(range(5, 90, 5))
    for _, table in TABLES:
        assert table["age"].tolist() == expected
        assert table["lx"].iloc[0] == 100_000
        assert table["qx"].iloc[-1] == 1


@pytest.mark.parametrize("key, published", TABLES, ids=IDS)
def test_published_table_implies_the_who_ax_values(key, published):
    ax = implied_ax(published["age"], published["lx"], published["dx"], published["Lx"])
    rule = who_ax(published["age"], infant_ax=INFANT_AX[key[0]])
    assert ax[:-1] == pytest.approx(rule[:-1], abs=1e-6)
    # In the open group the implied value is the published expectation of life.
    assert ax[-1] == pytest.approx(published["ex"].iloc[-1], rel=1e-9)


@pytest.mark.parametrize("key, published", TABLES, ids=IDS)
def test_rebuilt_table_matches_the_published_one(key, published):
    rule = who_ax(published["age"], infant_ax=INFANT_AX[key[0]])
    built = abridged_life_table(published["age"], published["mx"], ax=rule, open_ex=published["ex"].iloc[-1])
    assert built["qx"].to_numpy() == pytest.approx(published["qx"].to_numpy(), rel=1e-5)
    assert built["lx"].to_numpy() == pytest.approx(published["lx"].to_numpy(), abs=1e-3)
    assert built["dx"].to_numpy() == pytest.approx(published["dx"].to_numpy(), abs=1e-3)
    assert built["Lx"].to_numpy() == pytest.approx(published["Lx"].to_numpy(), abs=1e-2)
    assert built["Tx"].to_numpy() == pytest.approx(published["Tx"].to_numpy(), abs=5e-2)
    assert built["ex"].to_numpy() == pytest.approx(published["ex"].to_numpy(), abs=1e-6)


@pytest.mark.parametrize("key, published", TABLES, ids=IDS)
def test_published_open_group_rate_is_below_the_life_table_rate(key, published):
    # The finding the README reports: closing the table with 1 / mx overstates the
    # published expectation of life at 85 in every one of the 18 tables.
    last = published.iloc[-1]
    assert last["mx"] < last["dx"] / last["Lx"]
    assert 1 / last["mx"] > last["ex"]


def test_wrong_infant_ax_does_not_reproduce_pakistan():
    published = DATA[(DATA.country == "PAK") & (DATA.year == 2019) & (DATA.sex == "both")]
    built = abridged_life_table(published["age"], published["mx"], open_ex=published["ex"].iloc[-1])
    assert abs(built["ex"].iloc[0] - published["ex"].iloc[0]) > 0.01


def test_compare_all_has_one_row_per_table_and_gaps_of_one_sign():
    summary = compare_all(DATA)
    assert len(summary) == 18
    assert (summary["e0_gap"] > 0).all()
    assert (summary["open_ex_gap"] > 0).all()
    # The gap at birth is the gap at 85 times the share who reach 85.
    assert summary["e0_gap"].to_numpy() == pytest.approx(
        (summary["open_ex_gap"] * summary["share_reaching_open_age"]).to_numpy(), abs=1e-5
    )


def test_infant_ax_is_one_of_two_values_and_fixed_within_a_country():
    infants = infant_ax_by_country(pd.read_csv(RAW / "who_gho_infant_all_countries.csv"))
    rounded = infants["infant_ax"].round(1)
    assert np.abs(infants["infant_ax"] - rounded).max() < 1e-6
    assert set(rounded) == {0.1, 0.3}
    assert (rounded.groupby(infants["country"]).nunique() == 1).all()
    by_country = rounded.groupby(infants["country"]).first()
    assert by_country["USA"] == 0.1 and by_country["JPN"] == 0.1 and by_country["PAK"] == 0.3
