"""The committed French files reproduce Table I, Panel A of the paper within stated tolerances."""

import json
from pathlib import Path

import pandas as pd
import pytest

import run
from volman.paper import FACTORS, TABLE1_PANEL_A

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def table():
    monthly, daily = run.load()
    return run.replication_table(monthly, daily)


def test_raw_files_cover_the_sample():
    monthly, daily = run.load()
    assert monthly.index[0] == pd.Timestamp("1926-07-31")
    assert daily.index[0] == pd.Timestamp("1926-07-01")
    assert monthly.index[-1] >= pd.Timestamp("2015-04-30")
    assert monthly["Mom"].first_valid_index() == pd.Timestamp("1927-01-31")
    assert monthly["RMW"].first_valid_index() == pd.Timestamp("1963-07-31")
    sources = json.loads((ROOT / "data" / "raw" / "SOURCES.json").read_text())
    assert len(sources["files"]) == 6 and sources["retrieved"]


def test_observation_counts_match_the_paper_exactly(table):
    for factor in FACTORS:
        assert table.loc[factor, "n"] == TABLE1_PANEL_A[factor]["n"]
        assert table.loc[factor, "last_month"] == "2015-04"


def test_alphas_are_close_to_the_published_ones(table):
    # The French files are revised with each CRSP update, so the match is not exact.
    # The tolerance is 0.4 of a percentage point a year, under half of the smallest
    # published standard error.
    for factor in FACTORS:
        paper = TABLE1_PANEL_A[factor]
        assert abs(table.loc[factor, "alpha"] - paper["alpha"]) < 0.4, factor
        assert abs(table.loc[factor, "alpha_se"] - paper["alpha_se"]) < 0.1, factor
        assert abs(table.loc[factor, "beta"] - paper["beta"]) < 0.05, factor
        assert abs(table.loc[factor, "r2"] - paper["r2"]) < 0.05, factor
        assert abs(table.loc[factor, "rmse"] / paper["rmse"] - 1) < 0.1, factor


def test_which_alphas_are_distinguishable_from_zero_matches_the_paper(table):
    ours = {f: abs(table.loc[f, "alpha_t"]) > 1.96 for f in FACTORS}
    paper = {f: abs(v["alpha"] / v["alpha_se"]) > 1.96 for f, v in TABLE1_PANEL_A.items()}
    # HML sits on the line in the paper (1.97 / 1.02 = 1.93), so it is left out of the comparison.
    for factor in ["Mkt-RF", "SMB", "Mom", "RMW", "CMA"]:
        assert ours[factor] == paper[factor], factor
    assert ours == {"Mkt-RF": True, "SMB": False, "HML": False, "Mom": True, "RMW": True, "CMA": False}


def test_committed_table_is_what_the_code_produces(table, tmp_path):
    # Written to a temporary folder so the test never touches output/.
    fresh = tmp_path / "table1_replication.csv"
    table.to_csv(fresh, float_format="%.4f")
    committed = pd.read_csv(ROOT / "output" / "table1_replication.csv", index_col="factor")
    pd.testing.assert_frame_equal(pd.read_csv(fresh, index_col="factor"), committed, rtol=1e-6)
    assert (ROOT / "output" / "table1_replication.md").read_text() == run.to_markdown(table)
