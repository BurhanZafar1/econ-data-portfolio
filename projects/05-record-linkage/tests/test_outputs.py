"""The full pipeline: totals add up, signs make sense, committed outputs reproduce."""

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def fresh_run(tmp_path_factory):
    # Written to a temporary folder: the charts differ byte for byte between
    # matplotlib versions, so a run into output/ would modify committed files.
    out = tmp_path_factory.mktemp("output")
    subprocess.run([sys.executable, str(ROOT / "run.py"), "--output", str(out)],
                   check=True, capture_output=True)
    return {
        "out": out,
        "headline": json.loads((out / "headline.json").read_text()),
        "methods": pd.read_csv(out / "method_comparison.csv"),
        "params": pd.read_csv(out / "m_u_parameters.csv"),
        "blocking": pd.read_csv(out / "blocking_passes.csv"),
    }


def test_counts_add_up(fresh_run):
    methods = fresh_run["methods"]
    assert (methods["true_links_found"] + methods["missed_links"] == 5000).all()
    assert (methods["true_links_found"] + methods["false_links"] == methods["links"]).all()


def test_blocking_is_monotone(fresh_run):
    blocking = fresh_run["blocking"]
    assert blocking["pairs_cumulative"].is_monotonic_increasing
    assert blocking["completeness_cumulative"].is_monotonic_increasing
    assert blocking["completeness_cumulative"].iloc[-1] == pytest.approx(
        fresh_run["headline"]["pair_completeness"])


def test_agreement_is_evidence_for_a_match(fresh_run):
    params = fresh_run["params"]
    top = params.loc[params.groupby("field")["level"].idxmax()].set_index("field")
    bottom = params[params["level"] == 0].set_index("field")
    # Disagreeing is always evidence against; agreeing is evidence for, except
    # postcode, whose agreement is diluted because blocking used it as a key.
    assert (bottom["weight_bits"] < 0).all()
    assert (top.drop(index="postcode")["weight_bits"] > 0).all()
    assert (params.groupby("field")[["m", "u"]].sum().round(9) == 1).all().all()


def test_headline_numbers(fresh_run):
    headline = fresh_run["headline"]
    assert headline["candidate_pairs"] == 33_263
    assert headline["true_matches_in_candidates"] == 4_981
    methods = fresh_run["methods"].set_index("method")
    assert methods.loc["Exact merge on name and birth date", "true_links_found"] == 2_079
    assert methods.loc["Fellegi-Sunter, all fields, one to one", "true_links_found"] == 4_974
    assert methods.loc["Fellegi-Sunter, all fields, one to one", "false_links"] == 0


def test_fresh_tables_match_the_committed_ones(fresh_run):
    for name in ["method_comparison.csv", "m_u_parameters.csv", "blocking_passes.csv", "threshold_curve.csv"]:
        fresh = pd.read_csv(fresh_run["out"] / name)
        committed = pd.read_csv(ROOT / "output" / name)
        pd.testing.assert_frame_equal(fresh, committed, check_exact=False, rtol=1e-9)
    committed_headline = json.loads((ROOT / "output" / "headline.json").read_text())
    assert fresh_run["headline"].keys() == committed_headline.keys()
    for key, value in committed_headline.items():
        assert fresh_run["headline"][key] == pytest.approx(value, rel=1e-9)
