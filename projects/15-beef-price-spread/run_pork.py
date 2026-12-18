"""Repeat the shares and the pass through regression for pork and compare with beef.

    python run_pork.py

Writes the files in output/ whose names start with pork_ or beef_pork_, and two
charts. The beef side is recomputed from the same raw files as run.py, with the
same periods, lags and samples, so the two species are treated alike.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from beef_spread.compare import gap, side_by_side, yearly_means  # noqa: E402
from beef_spread.data import combine, load_current, load_historical, overlap_gap  # noqa: E402
from beef_spread.passthrough import (  # noqa: E402
    cent_changes,
    cumulative_response,
    estimate_pass_through,
    log_changes,
    pass_through_table,
)
from beef_spread.spread import SHARE_COLUMNS, add_spreads, share_change, summary_by_period  # noqa: E402
from run import LAGS, MAIN_LAG, PERIODS, samples  # noqa: E402

RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "output"
FILES = {
    "beef": ("choice_beef_historical.csv", "choice_beef_current.csv"),
    "pork": ("pork_historical.csv", "pork_current.csv"),
}
LABELS = {"beef": "Choice beef", "pork": "Pork"}


def load(species: str) -> tuple[pd.DataFrame, float]:
    historical = load_historical(RAW / FILES[species][0], species)
    current = load_current(RAW / FILES[species][1], species)
    return combine(historical, current), float(overlap_gap(historical, current).max())


def published_share_gap(spreads: pd.DataFrame) -> float:
    """Largest gap, in share points, between the farm share computed here and the
    farmers' share of the retail value that ERS prints in the current pork file."""
    frame = pd.read_csv(RAW / FILES["pork"][1], encoding="utf-8-sig").dropna(how="all")
    frame = frame[frame["Period_Number"].between(1, 12) & (frame["Data_Item"] == "Pork farmers' share of retail value")]
    months = pd.PeriodIndex.from_fields(
        year=frame["Year"].astype(int).to_numpy(), month=frame["Period_Number"].astype(int).to_numpy(), freq="M"
    )
    published = pd.Series(pd.to_numeric(frame["Value"]).to_numpy(), index=months)
    if published.empty:
        raise ValueError("the current pork file has no published farmers' share")
    return float((spreads.loc[published.index, "farm_share"] * 100 - published).abs().max())


def fits(panel: pd.DataFrame) -> list[tuple[str, object]]:
    logs, cents = log_changes(panel), cent_changes(panel)
    out = []
    for name, mask in samples(logs.index).items():
        for lag in LAGS:
            out.append(("log", estimate_pass_through(logs, mask, name, lag)))
    for name, mask in samples(cents.index).items():
        out.append(("cents", estimate_pass_through(cents, mask, name, MAIN_LAG)))
    return out


def figure_farm_share(yearly: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for species in FILES:
        ax.plot(yearly.index, yearly[f"{species}_farm_share"] * 100, label=LABELS[species], linewidth=1.6)
    ax.set_ylim(0, 80)
    ax.set_ylabel("Net farm value, percent of the retail value")
    ax.set_title("Farm share of the retail dollar, yearly means")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, "Source: USDA ERS Meat Price Spreads. The last year is incomplete.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig5_farm_share_beef_pork.png", dpi=150)
    plt.close(fig)


def figure_response(responses: dict[str, pd.DataFrame], title: str) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for ax, (species, response) in zip(axes, responses.items()):
        for column, se, label in [("up", "se_up", "Farm value rises"), ("down", "se_down", "Farm value falls")]:
            ax.plot(response["months_after"], response[column], marker="o", label=label)
            ax.fill_between(
                response["months_after"],
                response[column] - 1.96 * response[se],
                response[column] + 1.96 * response[se],
                alpha=0.18,
            )
        ax.axhline(0, color="black", linewidth=0.6)
        ax.set_title(LABELS[species])
        ax.set_xlabel("Months after the change in the farm value")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Cumulative elasticity of the retail value")
    axes[0].legend(frameon=False)
    fig.suptitle(title)
    fig.text(0.01, 0.01, "Bands are 1.96 Newey and West standard errors.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig6_response_beef_pork.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    panels, file_gap, spreads, by_period, results = {}, {}, {}, {}, {}
    for species in FILES:
        panels[species], file_gap[species] = load(species)
        spreads[species] = add_spreads(panels[species])
        s = spreads[species]
        # Sanity checks: the three parts add up to the retail value in every month.
        assert np.allclose(s["net_farm"] + s["farm_to_wholesale"] + s["wholesale_to_retail"], s["retail"], atol=1e-9)
        assert np.allclose(s[SHARE_COLUMNS].sum(axis=1), 1.0, atol=1e-12)
        by_period[species] = summary_by_period(s, PERIODS)
        results[species] = fits(panels[species])
    assert panels["beef"].index.equals(panels["pork"].index), "beef and pork cover different months"

    # The beef side must reproduce what run.py wrote, or the comparison is not like for like.
    beef_written = pd.read_csv(OUTPUT / "summary_by_period.csv", index_col="first_month")
    assert np.allclose(beef_written[SHARE_COLUMNS], by_period["beef"][SHARE_COLUMNS], atol=1e-4)

    share_gap = published_share_gap(spreads["pork"])
    assert share_gap < 0.11, f"farm share differs from the ERS published share by {share_gap:.3f} points"

    pork = spreads["pork"]
    pork.to_csv(OUTPUT / "pork_monthly_spreads.csv", float_format="%.4f")
    by_period["pork"].to_csv(OUTPUT / "pork_summary_by_period.csv", float_format="%.4f")

    period_columns = ["retail", "net_farm", "farm_to_retail", *SHARE_COLUMNS]
    periods = side_by_side(by_period, period_columns)
    periods.insert(0, "months", by_period["beef"]["months"])
    periods.insert(0, "last_month", by_period["beef"]["last_month"])
    periods["farm_share_beef_less_pork"] = gap(periods, "farm_share", "beef", "pork")
    periods.to_csv(OUTPUT / "beef_pork_by_period.csv", float_format="%.4f")

    yearly = side_by_side({k: yearly_means(v, SHARE_COLUMNS) for k, v in spreads.items()}, SHARE_COLUMNS)
    yearly.insert(0, "months", yearly_means(pork, SHARE_COLUMNS)["months"])
    yearly.to_csv(OUTPUT / "beef_pork_yearly_shares.csv", float_format="%.4f")

    tables = []
    for species, fitted in results.items():
        table = pass_through_table([r for _, r in fitted])
        table.insert(0, "units", [u for u, _ in fitted])
        table.insert(0, "species", species)
        tables.append(table)
    pass_through = pd.concat(tables, ignore_index=True)
    pass_through.to_csv(OUTPUT / "beef_pork_pass_through.csv", index=False, float_format="%.4f")

    responses, by_sample = {}, []
    for species, fitted in results.items():
        for units, r in fitted:
            if units == "log" and r.max_lag == MAIN_LAG:
                response = cumulative_response(r)
                by_sample.append(response.assign(sample=r.sample, species=species))
                if r.sample == "all months":
                    responses[species] = response
    pd.concat(by_sample).to_csv(OUTPUT / "beef_pork_cumulative_response.csv", index=False, float_format="%.4f")

    first, last = (PERIODS[0], "1979-12"), (PERIODS[-1], str(pork.index.max()))
    change = share_change(pork, first, last)
    assert abs(change.sum()) < 1e-12
    yearly_pork = yearly_means(pork, SHARE_COLUMNS)
    main_fit = {
        species: next(r for u, r in fitted if u == "log" and r.sample == "all months" and r.max_lag == MAIN_LAG)
        for species, fitted in results.items()
    }
    logs = log_changes(panels["pork"])
    headline = {
        "first_month": str(pork.index.min()),
        "last_month": str(pork.index.max()),
        "months": int(len(pork)),
        "months_from_current_file": int((panels["pork"]["source"] == "current").sum()),
        "largest_gap_between_files_cents": {k: round(v, 4) for k, v in file_gap.items()},
        "largest_gap_to_published_pork_farm_share_points": round(share_gap, 4),
        "pork_farm_share_first_period": round(float(by_period["pork"]["farm_share"].iloc[0]), 4),
        "pork_farm_share_last_period": round(float(by_period["pork"]["farm_share"].iloc[-1]), 4),
        "pork_share_change_first_to_last_period": {k: round(float(v), 4) for k, v in change.items()},
        "pork_farm_share_low_month": {"month": str(pork["farm_share"].idxmin()), "value": round(float(pork["farm_share"].min()), 4)},
        "pork_farm_share_low_year": {"year": int(yearly_pork["farm_share"].idxmin()), "value": round(float(yearly_pork["farm_share"].min()), 4)},
        "pork_farm_share_latest_years": {str(k): round(float(v), 4) for k, v in yearly_pork["farm_share"].tail(3).items()},
        "pork_farm_share_latest_month": round(float(pork["farm_share"].iloc[-1]), 4),
        "mean_farm_share": {k: round(float(v["farm_share"].mean()), 4) for k, v in spreads.items()},
        "std_monthly_log_change": {
            k: {c: round(float(v.std()), 4) for c, v in log_changes(p).items()} for k, p in panels.items()
        },
        "main_lag": MAIN_LAG,
        "all_months": {
            k: {
                "elasticity_up": round(r.long_run_up, 4),
                "se_up": round(r.se_up, 4),
                "elasticity_down": round(r.long_run_down, 4),
                "se_down": round(r.se_down, 4),
                "asymmetry_p": round(r.asym_p, 4),
                "same_month_up": round(r.same_month_up, 4),
                "same_month_down": round(r.same_month_down, 4),
                "r_squared": round(r.r_squared, 4),
                "nobs": r.nobs,
            }
            for k, r in main_fit.items()
        },
        "largest_pork_retail_log_changes": {str(k): round(float(v), 4) for k, v in logs["d_retail"].abs().nlargest(3).items()},
        "largest_pork_farm_log_changes": {str(k): round(float(v), 4) for k, v in logs["d_farm"].abs().nlargest(3).items()},
    }
    (OUTPUT / "pork_headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")

    figure_farm_share(yearly)
    figure_response(responses, f"Retail response to a farm value change, {pork.index.min()} to {pork.index.max()}")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(by_period["pork"].round(3).to_string())
    print()
    print(periods.round(3).to_string())
    print()
    print(pass_through.drop(columns=["hac_lags", "asym_diff", "asym_se"]).round(3).to_string(index=False))
    print()
    print(pd.concat(by_sample).round(3).to_string(index=False))
    print()
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
