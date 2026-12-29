"""Replicate Table I, Panel A of Moreira and Muir (2017) for the six factors in the French library.

Reads the committed files in data/raw (written by get_data.py) and writes the tables
and the chart to output/. Run from this folder:  python run.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from volman.managed import alpha_regression, managed_returns, realized_variance, sharpe_ratio
from volman.paper import END, FACTORS, TABLE1_PANEL_A

RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"


def load():
    monthly = pd.read_csv(RAW / "french_factors_monthly_pct.csv", index_col="date", parse_dates=True)
    daily = pd.read_csv(RAW / "french_factors_daily_pct.csv.xz", index_col="date", parse_dates=True)
    return monthly, daily


def replication_table(monthly: pd.DataFrame, daily: pd.DataFrame, end=END) -> pd.DataFrame:
    """One row per factor: this project's numbers beside the published ones."""
    rows = []
    for factor in FACTORS:
        series = managed_returns(monthly[factor], realized_variance(daily[factor]), end=end)
        fit = alpha_regression(series["managed"], series["f"])
        paper = TABLE1_PANEL_A[factor]
        rows.append({
            "factor": factor,
            "first_month": series.index[0].strftime("%Y-%m"),
            "last_month": series.index[-1].strftime("%Y-%m"),
            "n": fit["n"], "n_paper": paper["n"],
            "alpha": fit["alpha"], "alpha_paper": paper["alpha"],
            "alpha_se": fit["alpha_se"], "alpha_se_paper": paper["alpha_se"],
            "alpha_t": fit["alpha"] / fit["alpha_se"],
            "beta": fit["beta"], "beta_paper": paper["beta"],
            "r2": fit["r2"], "r2_paper": paper["r2"],
            "rmse": fit["rmse"], "rmse_paper": paper["rmse"],
            "sharpe_original": sharpe_ratio(series["f"]),
            "sharpe_managed": sharpe_ratio(series["managed"]),
            "weight_median": float(series["weight"].median()),
            "weight_share_above_3": float((series["weight"] > 3).mean()),
            "weight_max": float(series["weight"].max()),
            "weight_max_month": series["weight"].idxmax().strftime("%Y-%m"),
        })
    return pd.DataFrame(rows).set_index("factor")


def variance_definition_table(monthly: pd.DataFrame, daily: pd.DataFrame, end=END) -> pd.DataFrame:
    """Alpha when the monthly variance is the sum of squared deviations and when it is their average."""
    rows = []
    for factor in FACTORS:
        row = {"factor": factor}
        for name, average in (("sum", False), ("average", True)):
            series = managed_returns(monthly[factor], realized_variance(daily[factor], average=average), end=end)
            row[f"alpha_{name}"] = alpha_regression(series["managed"], series["f"])["alpha"]
        row["alpha_paper"] = TABLE1_PANEL_A[factor]["alpha"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("factor")


def to_markdown(table: pd.DataFrame) -> str:
    lines = [
        "| Factor | Months | Alpha | Paper | Standard error | Paper | Beta | Paper | R squared | Paper | RMSE | Paper |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for factor, r in table.iterrows():
        lines.append(
            f"| {factor} | {r.n} | {r.alpha:.2f} | {r.alpha_paper:.2f} | {r.alpha_se:.2f} | {r.alpha_se_paper:.2f} "
            f"| {r.beta:.2f} | {r.beta_paper:.2f} | {r.r2:.2f} | {r.r2_paper:.2f} | {r.rmse:.2f} | {r.rmse_paper:.2f} |"
        )
    return "\n".join(lines) + "\n"


def chart(table: pd.DataFrame, path: Path):
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = np.arange(len(table))
    ax.errorbar(x - 0.12, table["alpha"], yerr=1.96 * table["alpha_se"], fmt="o", color="#1f4e79",
                capsize=3, label="This project, French files of 2026-12")
    ax.errorbar(x + 0.12, table["alpha_paper"], yerr=1.96 * table["alpha_se_paper"], fmt="s", color="#c55a11",
                capsize=3, label="Moreira and Muir (2017), Table I, Panel A")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(table.index)
    ax.set_ylabel("Alpha of the managed factor (percent a year)")
    ax.set_title("Volatility managed factors, sample ending 2015-04, with 95 percent intervals", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    monthly, daily = load()
    table = replication_table(monthly, daily)
    table.to_csv(OUT / "table1_replication.csv", float_format="%.4f")
    (OUT / "table1_replication.md").write_text(to_markdown(table))
    variance_definition_table(monthly, daily).to_csv(OUT / "alpha_by_variance_definition.csv", float_format="%.4f")
    chart(table, OUT / "fig1_alpha_replication.png")
    show = table[["n", "alpha", "alpha_paper", "alpha_se", "alpha_se_paper", "alpha_t",
                  "sharpe_original", "sharpe_managed", "weight_median", "weight_share_above_3", "weight_max", "weight_max_month"]]
    print(show.round(2).to_string())


if __name__ == "__main__":
    main()
