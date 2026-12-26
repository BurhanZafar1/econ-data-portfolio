"""Which ages account for the change in life expectancy at birth between 2000 and 2019.

Run from this folder: python run_decomposition.py
Data: data/raw/who_gho_life_tables.csv, written by get_data.py from the WHO Global
Health Observatory API (see data/raw/source.json). The published tables are used
as they are; run.py shows that the code in this project reproduces them.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from life_table.arriaga import arriaga, arriaga_symmetric
from life_table.who import load_who

RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"
NAMES = {"USA": "United States", "JPN": "Japan", "PAK": "Pakistan"}
COUNTRIES = ["PAK", "USA", "JPN"]
SEXES = ["both", "female", "male"]
Y1, Y2 = 2000, 2019
# Broad age bands for the summary table: label and the starting ages that belong to it.
BANDS = [
    ("under_5", [0, 1]),
    ("5_to_24", [5, 10, 15, 20]),
    ("25_to_44", [25, 30, 35, 40]),
    ("45_to_64", [45, 50, 55, 60]),
    ("65_to_84", [65, 70, 75, 80]),
    ("85_and_over", [85]),
]


def age_label(age: int) -> str:
    if age == 0:
        return "<1"
    if age == 1:
        return "1-4"
    if age == 85:
        return "85+"
    return f"{age}-{age + 4}"


def main():
    OUT.mkdir(exist_ok=True)
    data = load_who(RAW / "who_gho_life_tables.csv")
    by_age, summary = [], []
    for country in COUNTRIES:
        for sex in SEXES:
            one = data[(data.country == country) & (data.sex == sex)]
            t1, t2 = one[one.year == Y1], one[one.year == Y2]
            parts = arriaga(t1, t2)
            sym = arriaga_symmetric(t1, t2)
            table = parts.assign(reverse=sym["reverse"], average=sym["contribution"])
            table.insert(0, "sex", sex)
            table.insert(0, "country", country)
            table["age"] = table["age"].astype(int)
            by_age.append(table)

            e1, e2 = float(t1["ex"].iloc[0]), float(t2["ex"].iloc[0])
            row = {"country": country, "sex": sex, f"e0_{Y1}": e1, f"e0_{Y2}": e2, "change": e2 - e1,
                   "sum_of_contributions": float(parts["contribution"].sum())}
            for label, ages in BANDS:
                row[label] = float(table.loc[table["age"].isin(ages), "contribution"].sum())
            row["direct"] = float(parts["direct"].sum())
            row["indirect"] = float(parts["indirect"].sum())
            row["max_abs_diff_forward_reverse"] = float((sym["forward"] - sym["reverse"]).abs().max())
            summary.append(row)

    by_age = pd.concat(by_age, ignore_index=True)
    summary = pd.DataFrame(summary)
    by_age.to_csv(OUT / "decomposition_by_age.csv", index=False, float_format="%.8g")
    summary.to_csv(OUT / "decomposition_summary.csv", index=False, float_format="%.8g")

    headline = {
        "years": [Y1, Y2],
        "max_abs_gap_between_sum_and_published_change_years": float(
            (summary["sum_of_contributions"] - summary["change"]).abs().max()),
        "max_abs_diff_between_directions_years": float(summary["max_abs_diff_forward_reverse"].max()),
        "both_sexes": {
            c: {k: round(float(v), 4) for k, v in
                summary[(summary.country == c) & (summary.sex == "both")].iloc[0].drop(["country", "sex"]).items()}
            for c in COUNTRIES
        },
    }
    (OUT / "decomposition_headline.json").write_text(json.dumps(headline, indent=2) + "\n")

    bands = [b for b, _ in BANDS]
    print(f"Change in life expectancy at birth, {Y1} to {Y2}, and the years due to each age band:")
    print(summary[["country", "sex", f"e0_{Y1}", f"e0_{Y2}", "change"] + bands].round(2).to_string(index=False))
    print(f"\nLargest gap between the sum of contributions and the published change: "
          f"{headline['max_abs_gap_between_sum_and_published_change_years']:.1e} years")
    print(f"Largest difference for one age group between the two directions: "
          f"{headline['max_abs_diff_between_directions_years']:.3f} years")

    # Figure: contribution of each age group, both sexes, one panel per country.
    fig, axes = plt.subplots(1, 3, figsize=(11, 5.2), sharey=True, sharex=True)
    for ax, country in zip(axes, COUNTRIES):
        t = by_age[(by_age.country == country) & (by_age.sex == "both")].reset_index(drop=True)
        s = summary[(summary.country == country) & (summary.sex == "both")].iloc[0]
        colors = ["#1f5a94" if v >= 0 else "#c8552b" for v in t["contribution"]]
        ax.barh(range(len(t)), t["contribution"], color=colors, height=0.75)
        ax.axvline(0, color="#444444", linewidth=0.8)
        ax.set_title(f"{NAMES[country]}\n{s[f'e0_{Y1}']:.1f} to {s[f'e0_{Y2}']:.1f} years ({s['change']:+.1f})",
                     fontsize=10, loc="left")
        ax.set_yticks(range(len(t)))
        ax.set_yticklabels([age_label(a) for a in t["age"]], fontsize=8)
        ax.grid(axis="x", color="#e5e5e5", linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ["top", "right"]:
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("Age group")
    axes[1].set_xlabel("Contribution to the change in life expectancy at birth, years")
    fig.suptitle(f"Ages behind the change in life expectancy at birth, {Y1} to {Y2}, both sexes",
                 fontsize=11, x=0.01, ha="left")
    fig.text(0.01, 0.012, "Blue adds years, orange takes years away. Arriaga decomposition of WHO Global Health "
             "Observatory life tables, retrieved 2026-12-24.", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.035, 1, 0.95))
    fig.savefig(OUT / "fig2_decomposition.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
