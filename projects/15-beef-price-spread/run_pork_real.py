"""Express the pork values and spreads in real cents and set them beside beef.

    python run_pork_real.py

Run after run.py. Writes the files in output/ whose names start with pork_real_
or beef_pork_real_, and one chart. Both species are deflated with the same CPI
file, the same fill for 2025-10 and the same base month as the beef table in
run.py, so the two real tables are in the same cents.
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

from beef_spread.compare import ratio_to_first, side_by_side  # noqa: E402
from beef_spread.real import CENTS_COLUMNS, CPI_SERIES, deflate_spreads, fill_gaps, load_cpi, trend_per_year  # noqa: E402
from beef_spread.spread import SHARE_COLUMNS, add_spreads, period_label, summary_by_period  # noqa: E402
from run import PERIODS  # noqa: E402
from run_pork import FILES, LABELS, load  # noqa: E402

RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "output"


def real_period_table(real: pd.DataFrame) -> pd.DataFrame:
    """Period means of the real cents columns, built as run.py builds the beef table."""
    table = summary_by_period(real, PERIODS)
    labels = [period_label(m, PERIODS) for m in real.index]
    table.insert(2, "wholesale", real.groupby(labels, sort=False)["wholesale"].mean())
    return table


def yearly_real(real: pd.DataFrame) -> pd.DataFrame:
    yearly = real[CENTS_COLUMNS].groupby(real.index.year).mean()
    yearly.index.name = "year"
    yearly.insert(0, "months", real.groupby(real.index.year).size())
    return yearly


def figure_spread(yearly: dict[str, pd.DataFrame], base_month: str) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for ax, column, title in [
        (axes[0], "wholesale_to_retail", "Wholesale to retail spread"),
        (axes[1], "net_farm", "Net farm value"),
    ]:
        for species, table in yearly.items():
            ax.plot(table.index, table[column], label=LABELS[species], linewidth=1.6)
        ax.set_title(title)
        ax.set_ylim(bottom=0)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel(f"Cents of {base_month} per retail pound, yearly means")
    axes[0].legend(frameon=False)
    fig.suptitle("Beef and pork in real terms")
    fig.text(
        0.01,
        0.01,
        "Sources: USDA ERS Meat Price Spreads; BLS CPI for All Urban Consumers via FRED. The last year is incomplete.",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig7_real_spread_beef_pork.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    spreads = {species: add_spreads(load(species)[0]) for species in FILES}
    assert spreads["beef"].index.equals(spreads["pork"].index), "beef and pork cover different months"
    months = spreads["pork"].index
    base_month = str(months.max())
    cpi, filled_months = fill_gaps(load_cpi(RAW / f"{CPI_SERIES}.csv").loc[str(months.min()) :])

    real, by_period, yearly = {}, {}, {}
    for species, s in spreads.items():
        r = deflate_spreads(s, cpi, base_month)
        # Sanity checks: deflating keeps the identity and the shares, and changes nothing in the base month.
        assert np.allclose(r["net_farm"] + r["farm_to_wholesale"] + r["wholesale_to_retail"], r["retail"], atol=1e-9)
        assert np.allclose(r[SHARE_COLUMNS], s[SHARE_COLUMNS], atol=1e-12)
        assert np.allclose(r.loc[base_month, CENTS_COLUMNS], s.loc[base_month, CENTS_COLUMNS])
        real[species], by_period[species], yearly[species] = r, real_period_table(r), yearly_real(r)

    # The beef side must reproduce what run.py wrote, or the two tables are not in the same cents.
    beef_written = pd.read_csv(OUTPUT / "summary_by_period_real.csv", index_col="first_month")
    assert np.allclose(beef_written[CENTS_COLUMNS], by_period["beef"][CENTS_COLUMNS], atol=1e-3)

    pork = real["pork"]
    pork[[*CENTS_COLUMNS, "cpi"]].to_csv(OUTPUT / "pork_real_monthly_spreads.csv", float_format="%.4f")
    by_period["pork"].to_csv(OUTPUT / "pork_real_summary_by_period.csv", float_format="%.4f")
    yearly["pork"].to_csv(OUTPUT / "pork_real_yearly.csv", float_format="%.4f")

    columns = ["retail", "net_farm", "farm_to_wholesale", "wholesale_to_retail", "farm_to_retail"]
    periods = side_by_side(by_period, columns)
    periods.insert(0, "months", by_period["beef"]["months"])
    periods.insert(0, "last_month", by_period["beef"]["last_month"])
    periods.to_csv(OUTPUT / "beef_pork_real_by_period.csv", float_format="%.4f")

    ratios = side_by_side({k: ratio_to_first(v, columns) for k, v in by_period.items()}, columns)
    ratios.to_csv(OUTPUT / "beef_pork_real_ratio_to_1970s.csv", float_format="%.4f")

    figure_spread(yearly, base_month)

    nominal = {k: summary_by_period(v, PERIODS) for k, v in spreads.items()}
    first, last = by_period["pork"].iloc[0], by_period["pork"].iloc[-1]
    yp = yearly["pork"]
    above = yp["wholesale_to_retail"] > yp["net_farm"]
    beef_above = yearly["beef"]["wholesale_to_retail"] > yearly["beef"]["net_farm"]
    change = last[columns] - first[columns]
    identity_gap = change["retail"] - change["net_farm"] - change["farm_to_wholesale"] - change["wholesale_to_retail"]
    assert abs(identity_gap) < 1e-9
    headline = {
        "base_month": base_month,
        "cpi_series": CPI_SERIES,
        "cpi_months_filled": [str(m) for m in filled_months],
        "pork_ratio_last_period_to_first_period_nominal": {
            c: round(float(nominal["pork"][c].iloc[-1] / nominal["pork"][c].iloc[0]), 4) for c in columns
        },
        "ratio_last_period_to_first_period_real": {
            k: {c: round(float(v[c].iloc[-1] / v[c].iloc[0]), 4) for c in columns} for k, v in by_period.items()
        },
        "change_last_period_less_first_period_real_cents": {
            k: {c: round(float(v[c].iloc[-1] - v[c].iloc[0]), 2) for c in columns} for k, v in by_period.items()
        },
        "pork_lowest_period_real": {
            c: {"first_month": str(by_period["pork"][c].idxmin()), "value": round(float(by_period["pork"][c].min()), 2)}
            for c in columns
        },
        "pork_highest_period_real": {
            c: {"first_month": str(by_period["pork"][c].idxmax()), "value": round(float(by_period["pork"][c].max()), 2)}
            for c in columns
        },
        "pork_monthly_high_real": {c: {"month": str(pork[c].idxmax()), "value": round(float(pork[c].max()), 2)} for c in columns},
        "pork_monthly_low_real": {c: {"month": str(pork[c].idxmin()), "value": round(float(pork[c].min()), 2)} for c in columns},
        "pork_highest_years_real_retail": {str(k): round(float(v), 2) for k, v in yp["retail"].nlargest(3).items()},
        "pork_lowest_years_real_retail": {str(k): round(float(v), 2) for k, v in yp["retail"].nsmallest(3).items()},
        "pork_lowest_years_real_net_farm": {str(k): round(float(v), 2) for k, v in yp["net_farm"].nsmallest(3).items()},
        "pork_highest_years_real_wholesale_to_retail": {
            str(k): round(float(v), 2) for k, v in yp["wholesale_to_retail"].nlargest(3).items()
        },
        "pork_first_year_wholesale_to_retail_above_net_farm": int(above.index[above].min()),
        "pork_wholesale_to_retail_above_net_farm_in_every_year_from": int(above.index[~above].max()) + 1,
        "beef_years_wholesale_to_retail_above_net_farm": [int(y) for y in beef_above.index[beef_above]],
        "pork_latest_years_real": {
            str(year): {c: round(float(yp.loc[year, c]), 2) for c in columns} for year in yp.index[-2:]
        },
        "wholesale_to_retail_trend_real_cents_per_year": {
            k: round(trend_per_year(v["wholesale_to_retail"]), 3) for k, v in real.items()
        },
        "wholesale_to_retail_real_pork_less_beef_by_period": {
            str(k): round(float(v), 2)
            for k, v in (by_period["pork"]["wholesale_to_retail"] - by_period["beef"]["wholesale_to_retail"]).items()
        },
        "retail_real_pork_as_share_of_beef_by_period": {
            str(k): round(float(v), 4) for k, v in (by_period["pork"]["retail"] / by_period["beef"]["retail"]).items()
        },
    }
    (OUTPUT / "pork_real_headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(by_period["pork"].round(1).to_string())
    print()
    print(periods.round(1).to_string())
    print()
    print(ratios.round(3).to_string())
    print()
    print(yp.round(1).tail(8).to_string())
    print()
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
