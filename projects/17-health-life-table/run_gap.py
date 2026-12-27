"""Which ages hold the gap in life expectancy at birth between the United States and Japan.

Run from this folder: python run_gap.py
Data: data/raw/who_gho_life_tables.csv, written by get_data.py from the WHO Global
Health Observatory API (see data/raw/source.json). The published tables are used
as they are; run.py shows that the code in this project reproduces them.

The Arriaga decomposition needs a first and a second table. Between two years the
earlier one is the natural first. Between two countries there is none, so the
headline here is the average of the two directions (`arriaga_symmetric`), and both
directions are written to the output beside it.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from life_table.arriaga import arriaga_symmetric
from life_table.who import load_who
from run_decomposition import BANDS, age_label

RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"
LOW, HIGH = "USA", "JPN"  # the gap is Japan minus the United States
SEXES = ["both", "female", "male"]
YEARS = [2000, 2019]
UNDER_65 = [a for label, ages in BANDS[:4] for a in ages]


def gap_tables(data: pd.DataFrame, low: str = LOW, high: str = HIGH, years=YEARS, sexes=SEXES):
    """Decompose e0 of `high` minus e0 of `low` by age for each year and sex.

    Returns (by_age, summary). by_age has one row per year, sex and age group with
    the contribution in each direction, their average, and the death rate of `low`
    over that of `high`. summary has one row per year and sex with the published
    gap, the sum of the parts and the years in each broad age band.
    """
    by_age, summary = [], []
    for year in years:
        for sex in sexes:
            one = data[(data.year == year) & (data.sex == sex)]
            t_low = one[one.country == low].sort_values("age")
            t_high = one[one.country == high].sort_values("age")
            sym = arriaga_symmetric(t_low, t_high)
            table = pd.DataFrame({
                "year": year,
                "sex": sex,
                "age": sym["age"].astype(int).to_numpy(),
                "low_first": sym["forward"].to_numpy(),
                "high_first": sym["reverse"].to_numpy(),
                "average": sym["contribution"].to_numpy(),
                "death_rate_ratio": t_low["mx"].to_numpy() / t_high["mx"].to_numpy(),
            })
            by_age.append(table)

            e_low, e_high = float(t_low["ex"].iloc[0]), float(t_high["ex"].iloc[0])
            row = {"year": year, "sex": sex, f"e0_{low}": e_low, f"e0_{high}": e_high, "gap": e_high - e_low,
                   "sum_of_contributions": float(table["average"].sum())}
            for label, ages in BANDS:
                row[label] = float(table.loc[table["age"].isin(ages), "average"].sum())
            row["under_65"] = float(table.loc[table["age"].isin(UNDER_65), "average"].sum())
            # With no gap there is nothing to take a share of.
            row["share_under_65"] = row["under_65"] / row["gap"] if row["gap"] != 0 else float("nan")
            row["max_abs_diff_between_directions"] = float((table["low_first"] - table["high_first"]).abs().max())
            summary.append(row)
    return pd.concat(by_age, ignore_index=True), pd.DataFrame(summary)


def main():
    OUT.mkdir(exist_ok=True)
    data = load_who(RAW / "who_gho_life_tables.csv")
    by_age, summary = gap_tables(data)
    by_age.to_csv(OUT / "gap_by_age.csv", index=False, float_format="%.8g")
    summary.to_csv(OUT / "gap_summary.csv", index=False, float_format="%.8g")

    def pick(year, sex):
        return summary[(summary.year == year) & (summary.sex == sex)].iloc[0]

    headline = {
        "gap_is": f"{HIGH} minus {LOW}",
        "max_abs_gap_between_sum_and_published_gap_years": float(
            (summary["sum_of_contributions"] - summary["gap"]).abs().max()),
        "max_abs_diff_between_directions_years": float(summary["max_abs_diff_between_directions"].max()),
        "by_year_and_sex": {
            str(year): {sex: {k: round(float(v), 4) for k, v in pick(year, sex).drop(["year", "sex"]).items()}
                        for sex in SEXES}
            for year in YEARS
        },
    }
    (OUT / "gap_headline.json").write_text(json.dumps(headline, indent=2) + "\n")

    bands = [b for b, _ in BANDS]
    print(f"Life expectancy at birth, {HIGH} minus {LOW}, and the years of the gap in each age band:")
    print(summary[["year", "sex", f"e0_{LOW}", f"e0_{HIGH}", "gap"] + bands + ["share_under_65"]]
          .round(2).to_string(index=False))
    print(f"\nLargest gap between the sum of contributions and the published gap: "
          f"{headline['max_abs_gap_between_sum_and_published_gap_years']:.1e} years")
    print(f"Largest difference for one age group between the two directions: "
          f"{headline['max_abs_diff_between_directions_years']:.3f} years")

    # Figure: contribution of each age group to the 2019 gap, females and males side by side.
    year = YEARS[-1]
    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    ages = sorted(by_age["age"].unique())
    y = np.arange(len(ages))
    for offset, sex, color in [(-0.2, "female", "#7a3b8f"), (0.2, "male", "#2a8a6a")]:
        t = by_age[(by_age.year == year) & (by_age.sex == sex)].sort_values("age")
        s = pick(year, sex)
        ax.barh(y + offset, t["average"], height=0.38, color=color,
                label=f"{sex.capitalize()}: gap {s['gap']:.2f} years, {100 * s['share_under_65']:.0f} percent below age 65")
    ax.set_yticks(y)
    ax.set_yticklabels([age_label(a) for a in ages], fontsize=8)
    ax.set_ylabel("Age group")
    ax.set_xlabel("Contribution to the gap in life expectancy at birth, years")
    ax.grid(axis="x", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    ax.set_title(f"Ages that hold the gap in life expectancy at birth between Japan and the United States, {year}",
                 fontsize=11, loc="left")
    fig.text(0.01, 0.012, "Japan minus the United States. Arriaga decomposition, average of the two directions, of WHO "
             "Global Health Observatory life tables, retrieved 2026-12-24.", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.savefig(OUT / "fig3_gap_usa_japan.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
