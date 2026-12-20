"""Ask whether the fall in the real pork farm to wholesale spread between 1977 and
1982 looks like a change in the series or a change in the market.

    python run_pork_series.py

Run after run.py. Writes the files in output/ whose names start with
pork_series_ and one chart. Two descriptive checks, both in
`src/beef_spread/series_change.py`:

* the log change in the real spread between 1977 and 1982 is split into the
  change in the spread in the cents of the day and the change in the price level;
* a single move between two levels is fitted to each spread over 1974-01 to
  1986-12, searching over the starting month and over how many months the move
  takes. One month is a step, which is what a change of source would look like
  if the earlier values were left as they were.

Two further checks look at the published file itself:

* the number of decimals each value is printed with, by month. Values that ERS
  typed in from a printed table carry one decimal and values that come out of a
  calculation carry several, so the month where that changes is a seam between
  two ways the file was put together;
* the one month change of each pork and beef value at that seam, set against all
  the one month changes from 1970 to 1998.

What the ERS documentation says on the question is recorded in the README.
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

from beef_spread.real import CPI_SERIES, deflate_spreads, fill_gaps, load_cpi  # noqa: E402
from beef_spread.series_change import (  # noqa: E402
    change_at_month,
    decimal_places,
    first_month_with_more_decimals,
    fit_ramp,
    largest_monthly_moves,
    log_change_parts,
    ramp,
)
from beef_spread.spread import add_spreads  # noqa: E402
from run_pork import FILES, LABELS, load  # noqa: E402

RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "output"
FIRST_YEAR, LAST_YEAR = 1977, 1982
WINDOW = ("1974-01", "1986-12")
MAX_LENGTH = 120
SPREADS = ["farm_to_wholesale", "wholesale_to_retail", "farm_to_retail"]
# A move of some other length fits "about as well" as the best one when its sum of
# squared residuals is within this factor of the smallest. A reading aid, not a test.
CLOSE = 1.05
VALUES = ["retail", "wholesale", "gross_farm", "net_farm", "byproduct"]
REFERENCE = ("1970-02", "1998-12")


def printed_decimals(species: str) -> tuple[pd.DataFrame, dict[str, str | None]]:
    """Largest number of printed decimals by year and data item in a historical file,
    and for each item the first month printed with more than one decimal."""
    frame = pd.read_csv(RAW / FILES[species][0], dtype=str)
    frame["places"] = decimal_places(frame["Value"])
    months = pd.PeriodIndex.from_fields(
        year=frame["Year"].astype(int).to_numpy(), month=frame["Month-number"].astype(int).to_numpy(), freq="M"
    )
    by_year = frame.groupby([frame["Year"].astype(int), "Data_Item"])["places"].max().unstack()
    by_year.index.name = "year"
    first = {}
    for item, rows in frame.groupby("Data_Item"):
        month = first_month_with_more_decimals(months[rows.index], rows["places"])
        first[item] = None if month is None else str(month)
    return by_year, first


def figure(nominal: pd.Series, real: pd.Series, fits: dict[str, dict], base_month: str) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    x = nominal.index.to_timestamp()
    for ax, series, key, title in [
        (axes[0], nominal, "nominal", "Cents of the day"),
        (axes[1], real, "real", f"{base_month} cents"),
    ]:
        ax.plot(x, series.to_numpy(), linewidth=1.1, label="Monthly spread")
        fit = fits[key]
        last_old = list(series.index.astype(str)).index(fit["last_old_month"])
        level = series.iloc[: last_old + 1].mean()
        fitted = level + fit["size"] * ramp(len(series), last_old, fit["length"])
        ax.plot(x, fitted, linewidth=1.8, label=f"Best single move, {fit['length']} months")
        ax.set_ylim(0, None)
        ax.set_title(title)
        ax.set_ylabel("Cents per retail pound")
        ax.grid(alpha=0.3)
        ax.legend(frameon=False)
    fig.suptitle("Pork farm to wholesale spread, 1974 to 1986")
    fig.text(
        0.01,
        0.01,
        "Source: USDA ERS Meat Price Spreads; CPIAUCSL from FRED. The fitted line is drawn from the mean before the move"
        " and leaves out the month of year means.",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(OUTPUT / "fig8_pork_farm_to_wholesale_1974_1986.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    spreads = {species: add_spreads(load(species)[0]) for species in FILES}
    months = spreads["pork"].index
    base_month = str(months.max())
    cpi, _ = fill_gaps(load_cpi(RAW / f"{CPI_SERIES}.csv").loc[str(months.min()) :])
    real = {species: deflate_spreads(s, cpi, base_month) for species, s in spreads.items()}

    # The real pork series must be the one run_pork_real.py wrote.
    written = pd.read_csv(OUTPUT / "pork_real_monthly_spreads.csv", index_col="month")
    assert np.allclose(written[SPREADS].to_numpy(), real["pork"][SPREADS].to_numpy(), atol=1e-3)

    # 1. Price level against the spread in the cents of the day.
    parts_rows = []
    for species in FILES:
        for column in SPREADS:
            parts = log_change_parts(spreads[species][column], real[species][column], FIRST_YEAR, LAST_YEAR)
            assert abs(parts["log_change_real"] - parts["log_change_nominal"] + parts["log_change_price_level"]) < 1e-12
            parts_rows.append({"species": species, "spread": column, **parts})
    parts_table = pd.DataFrame(parts_rows)
    parts_table.to_csv(OUTPUT / "pork_series_log_change_1977_1982.csv", index=False, float_format="%.4f")
    cpi_years = cpi.groupby(cpi.index.year).mean()
    cpi_log_change = float(np.log(cpi_years.loc[LAST_YEAR] / cpi_years.loc[FIRST_YEAR]))

    # 2. One step or a slow move.
    fit_rows, by_length, pork_fits = [], [], {}
    for species in FILES:
        for column in SPREADS:
            for kind, frame in [("nominal", spreads[species]), ("real", real[species])]:
                series = frame.loc[WINDOW[0] : WINDOW[1], column]
                best, table = fit_ramp(series, MAX_LENGTH)
                close = table.loc[table["ssr_ratio"] <= CLOSE, "length"]
                level_before = float(series.loc[: best["last_old_month"]].mean())
                fit_rows.append(
                    {
                        "species": species,
                        "spread": column,
                        "cents": kind,
                        **best,
                        "mean_before_move": level_before,
                        "shortest_close_length": int(close.min()),
                        "longest_close_length": int(close.max()),
                    }
                )
                table.insert(0, "cents", kind)
                table.insert(0, "spread", column)
                table.insert(0, "species", species)
                by_length.append(table)
                if species == "pork" and column == "farm_to_wholesale":
                    pork_fits[kind] = best
    fit_table = pd.DataFrame(fit_rows)
    fit_table.to_csv(OUTPUT / "pork_series_ramp_fit.csv", index=False, float_format="%.4f")
    pd.concat(by_length).to_csv(OUTPUT / "pork_series_ramp_fit_by_length.csv", index=False, float_format="%.4f")

    window_nominal = spreads["pork"].loc[WINDOW[0] : WINDOW[1], "farm_to_wholesale"]
    window_real = real["pork"].loc[WINDOW[0] : WINDOW[1], "farm_to_wholesale"]
    moves = largest_monthly_moves(window_nominal, top=8)
    moves.to_csv(OUTPUT / "pork_series_largest_monthly_moves.csv", index=False, float_format="%.4f")
    january = window_nominal.diff().dropna()
    january = january[january.index.month == 1]

    # 3. How the file was printed, and the one month change at the seam.
    decimals, first_long = {}, {}
    for species in FILES:
        decimals[species], first_long[species] = printed_decimals(species)
        decimals[species].to_csv(OUTPUT / f"pork_series_printed_decimals_{species}.csv")
    pork_seams = set(first_long["pork"].values())
    assert len(pork_seams) == 1 and None not in pork_seams, "the pork items do not share one seam month"
    seam = pork_seams.pop()
    before = str(pd.Period(seam, freq="M") - 1)
    seam_rows = []
    for species in FILES:
        table = change_at_month(spreads[species][VALUES], seam, *REFERENCE)
        table.insert(0, "species", species)
        seam_rows.append(table)
    seam_table = pd.concat(seam_rows, ignore_index=True)
    seam_table.to_csv(OUTPUT / "pork_series_change_at_seam.csv", index=False, float_format="%.4f")

    yearly_nominal = spreads["pork"]["farm_to_wholesale"].groupby(months.year).mean()
    figure(window_nominal, window_real, pork_fits, base_month)

    pork_parts = parts_table[(parts_table["species"] == "pork") & (parts_table["spread"] == "farm_to_wholesale")].iloc[0]
    headline = {
        "base_month": base_month,
        "years_compared": [FIRST_YEAR, LAST_YEAR],
        "window": list(WINDOW),
        "max_length_months": MAX_LENGTH,
        "close_factor": CLOSE,
        "cpi_log_change_between_yearly_means": round(cpi_log_change, 4),
        "pork_farm_to_wholesale": {
            "nominal_cents": [round(float(pork_parts["nominal_first"]), 2), round(float(pork_parts["nominal_last"]), 2)],
            "real_cents": [round(float(pork_parts["real_first"]), 2), round(float(pork_parts["real_last"]), 2)],
            "log_change_real": round(float(pork_parts["log_change_real"]), 4),
            "log_change_nominal": round(float(pork_parts["log_change_nominal"]), 4),
            "log_change_price_level": round(float(pork_parts["log_change_price_level"]), 4),
            "share_of_real_fall_from_price_level": round(
                float(-pork_parts["log_change_price_level"] / pork_parts["log_change_real"]), 4
            ),
            "nominal_yearly_means_1974_1986": {str(y): round(float(yearly_nominal.loc[y]), 2) for y in range(1974, 1987)},
            "nominal_yearly_min_max_1970_1986": [
                round(float(yearly_nominal.loc[1970:1986].min()), 2),
                round(float(yearly_nominal.loc[1970:1986].max()), 2),
            ],
            "january_changes_nominal_mean": round(float(january.mean()), 2),
            "january_changes_negative": int((january < 0).sum()),
            "january_changes_count": int(len(january)),
        },
        "file_seam": {
            "pork_first_month_with_more_than_one_decimal": first_long["pork"],
            "beef_first_month_with_more_than_one_decimal": first_long["beef"],
            "seam_month": seam,
            "pork_farm_to_wholesale_nominal": {
                before: round(float(spreads["pork"].loc[before, "farm_to_wholesale"]), 2),
                seam: round(float(spreads["pork"].loc[seam, "farm_to_wholesale"]), 2),
            },
            "reference_months": list(REFERENCE),
            "change_at_seam": {
                f"{r['species']}_{r['series']}": {
                    "log_change": round(float(r["log_change"]), 4),
                    "in_sd": round(float(r["in_sd"]), 2),
                    "rank": int(r["rank"]),
                }
                for _, r in seam_table.iterrows()
            },
            "largest_one_month_changes_pork_farm_to_wholesale_nominal": [
                {"month": r["month"], "change": round(float(r["change"]), 2), "in_sd": round(float(r["in_sd"]), 2)}
                for _, r in moves.iterrows()
            ],
        },
        "ramp_fits": {
            f"{r['species']}_{r['spread']}_{r['cents']}": {
                "length": int(r["length"]),
                "last_old_month": r["last_old_month"],
                "first_new_month": r["first_new_month"],
                "size": round(float(r["size"]), 2),
                "mean_before_move": round(float(r["mean_before_move"]), 2),
                "ssr_step_ratio": round(float(r["ssr_step_ratio"]), 3),
                "r2_gain": round(float(r["r2_gain"]), 3),
                "r2_gain_step": round(float(r["r2_gain_step"]), 3),
                "close_lengths": [int(r["shortest_close_length"]), int(r["longest_close_length"])],
            }
            for r in fit_rows
        },
    }
    (OUTPUT / "pork_series_headline.json").write_text(json.dumps(headline, indent=2) + "\n")
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
