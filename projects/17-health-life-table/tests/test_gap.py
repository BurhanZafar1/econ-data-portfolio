"""Tests for run_gap.py: the gap in life expectancy at birth between two countries by age."""

import numpy as np
import pandas as pd
import pytest

from conftest import ROOT  # noqa: F401  (puts src on the path)
import sys

sys.path.insert(0, str(ROOT))

from life_table.who import load_who
from run_gap import SEXES, YEARS, gap_tables

WHO = load_who(ROOT / "data" / "raw" / "who_gho_life_tables.csv")
BY_AGE, SUMMARY = gap_tables(WHO)
CASES = [(y, s) for y in YEARS for s in SEXES]


@pytest.mark.parametrize("year,sex", CASES)
def test_parts_add_up_to_the_published_gap_in_both_directions(year, sex):
    one = WHO[(WHO.year == year) & (WHO.sex == sex) & (WHO.age == 0)].set_index("country")["ex"]
    published = one["JPN"] - one["USA"]
    t = BY_AGE[(BY_AGE.year == year) & (BY_AGE.sex == sex)]
    assert len(t) == 19
    for column in ["low_first", "high_first", "average"]:
        assert t[column].sum() == pytest.approx(published, abs=1e-6)
    row = SUMMARY[(SUMMARY.year == year) & (SUMMARY.sex == sex)].iloc[0]
    assert row["gap"] == pytest.approx(published, abs=1e-12)


@pytest.mark.parametrize("year,sex", CASES)
def test_bands_cover_every_age_group_once(year, sex):
    row = SUMMARY[(SUMMARY.year == year) & (SUMMARY.sex == sex)].iloc[0]
    bands = ["under_5", "5_to_24", "25_to_44", "45_to_64", "65_to_84", "85_and_over"]
    assert row[bands].sum() == pytest.approx(row["sum_of_contributions"], abs=1e-12)
    assert row["under_65"] == pytest.approx(row[bands[:4]].sum(), abs=1e-12)


@pytest.mark.parametrize("year,sex", CASES)
def test_higher_death_rate_at_every_age_means_every_age_adds_to_the_gap(year, sex):
    # The WHO death rate of the United States is above Japan's in every age group of these
    # tables, so no age group can take years away from the gap in either direction.
    t = BY_AGE[(BY_AGE.year == year) & (BY_AGE.sex == sex)]
    assert (t["death_rate_ratio"] > 1).all()
    assert (t[["low_first", "high_first", "average"]] > 0).all().all()


def test_swapping_the_countries_changes_the_sign_and_nothing_else():
    by_age, summary = gap_tables(WHO, low="JPN", high="USA")
    np.testing.assert_allclose(by_age["average"], -BY_AGE["average"], atol=1e-12)
    np.testing.assert_allclose(summary["gap"], -SUMMARY["gap"], atol=1e-12)
    np.testing.assert_allclose(summary["share_under_65"], SUMMARY["share_under_65"], atol=1e-12)


def test_a_country_compared_with_a_copy_of_itself_has_no_gap():
    usa = WHO[WHO.country == "USA"]
    twin = usa.assign(country="TWIN")
    by_age, summary = gap_tables(pd.concat([usa, twin]), low="USA", high="TWIN")
    assert (by_age[["low_first", "high_first", "average"]] == 0).all().all()
    assert (by_age["death_rate_ratio"] == 1).all()
    assert (summary["gap"] == 0).all()
    assert summary["share_under_65"].isna().all()
