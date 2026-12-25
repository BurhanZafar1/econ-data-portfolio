"""Rebuild 18 published WHO life tables from their death rates and report the differences.

Run from this folder: python run.py
Data: data/raw/who_gho_life_tables.csv and who_gho_infant_all_countries.csv, written
by get_data.py from the WHO Global Health Observatory API (see data/raw/source.json).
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

from life_table.table import abridged_life_table, who_ax
from life_table.who import compare_all, infant_ax_by_country, load_who

RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"
NAMES = {"USA": "United States", "JPN": "Japan", "PAK": "Pakistan"}
SEX_ORDER = ["female", "male", "both"]


def main():
    OUT.mkdir(exist_ok=True)
    data = load_who(RAW / "who_gho_life_tables.csv")
    summary = compare_all(data)
    summary.to_csv(OUT / "reproduction_by_table.csv", index=False, float_format="%.10g")

    # One rebuilt table in full, beside the published one.
    one = data[(data.country == "USA") & (data.year == 2019) & (data.sex == "female")].reset_index(drop=True)
    built = abridged_life_table(one["age"], one["mx"], ax=who_ax(one["age"]), open_ex=one["ex"].iloc[-1])
    side = built[["age", "n", "mx", "ax", "qx", "lx", "ex"]].copy()
    side["qx_who"], side["lx_who"], side["ex_who"] = one["qx"], one["lx"], one["ex"]
    side.to_csv(OUT / "usa_2019_female_rebuilt.csv", index=False, float_format="%.8g")

    infants = infant_ax_by_country(pd.read_csv(RAW / "who_gho_infant_all_countries.csv"))
    infants["infant_ax"] = infants["infant_ax"].round(1)
    per_country = infants.groupby("country")["infant_ax"].agg(["min", "max"])
    counts = per_country["min"].value_counts().sort_index()
    m0_range = infants.groupby("infant_ax")["m0"].agg(["min", "max", "count"])
    m0_range.to_csv(OUT / "infant_ax_groups.csv", float_format="%.6g")

    headline = {
        "tables": int(len(summary)),
        "max_abs_diff_qx": float(summary["max_diff_qx"].max()),
        "max_rel_diff_qx": float(summary["max_rel_diff_qx"].max()),
        "max_abs_diff_lx_per_100k": float(summary["max_diff_lx_per_100k"].max()),
        "max_abs_diff_ex_years_open_group_from_table": float(summary["max_diff_ex_anchored"].max()),
        "e0_gap_years_when_closed_with_1_over_m": {
            "min": float(summary["e0_gap"].min()),
            "max": float(summary["e0_gap"].max()),
        },
        "open_ex_gap_years": {
            "min": float(summary["open_ex_gap"].min()),
            "max": float(summary["open_ex_gap"].max()),
        },
        "published_open_mx_over_life_table_mx": {
            "min": float(summary["open_mx_ratio"].min()),
            "max": float(summary["open_mx_ratio"].max()),
        },
        "countries_in_infant_file": int(len(per_country)),
        "countries_with_infant_ax_0.1": int(counts.get(0.1, 0)),
        "countries_with_infant_ax_0.3": int(counts.get(0.3, 0)),
        "countries_whose_infant_ax_differs_between_2000_and_2019": int((per_country["min"] != per_country["max"]).sum()),
        "infant_death_rate_range_by_infant_ax": {
            str(k): {"min": float(v["min"]), "max": float(v["max"])} for k, v in m0_range.iterrows()
        },
    }
    (OUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n")

    show = summary[["country", "year", "sex", "e0_published", "e0_closed_with_1_over_m", "e0_gap",
                    "open_ex_published", "open_ex_1_over_m", "share_reaching_open_age"]]
    print("Rebuilt from the published death rates, open group taken from the table:")
    print(f"  largest difference in ex over 18 tables: {headline['max_abs_diff_ex_years_open_group_from_table']:.1e} years")
    print(f"  largest difference in lx: {headline['max_abs_diff_lx_per_100k']:.1e} per 100,000 births")
    print("\nOpen group closed with 1 / mx instead:")
    print(show.round(3).to_string(index=False))
    print(f"\nInfant ax: 0.1 in {headline['countries_with_infant_ax_0.1']} countries, "
          f"0.3 in {headline['countries_with_infant_ax_0.3']}")

    # Figure: expectation of life at 85, published against 1 / mx.
    plot = summary.assign(sex=pd.Categorical(summary["sex"], SEX_ORDER)).sort_values(
        ["country", "year", "sex"], ascending=[True, False, False]
    ).reset_index(drop=True)
    labels = [f"{NAMES[r.country]} {r.year}, {r.sex}" for r in plot.itertuples()]
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    y = range(len(plot))
    ax.hlines(y, plot["open_ex_published"], plot["open_ex_1_over_m"], color="#b0b0b0", linewidth=2, zorder=1)
    ax.scatter(plot["open_ex_published"], y, color="#1f5a94", s=45, zorder=2, label="Published by WHO")
    ax.scatter(plot["open_ex_1_over_m"], y, color="#c8552b", s=45, marker="D", zorder=2,
               label="1 / published death rate at 85 and over")
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("Expectation of life at age 85, years")
    ax.set_title("Closing the table with 1 / mx overstates life expectancy at 85\nin all 18 WHO tables",
                 fontsize=11, loc="left")
    ax.grid(axis="x", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)
    for side_name in ["top", "right"]:
        ax.spines[side_name].set_visible(False)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, -0.1), ncol=2, fontsize=9)
    fig.text(0.01, 0.012, "Source: WHO Global Health Observatory life tables, retrieved 2026-12-24.", fontsize=8,
             color="#555555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "fig1_open_group.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
