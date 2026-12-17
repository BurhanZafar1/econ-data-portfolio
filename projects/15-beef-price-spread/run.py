"""Reproduce every table, chart and number in the README: python run.py"""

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

from beef_spread.data import combine, load_current, load_historical, overlap_gap  # noqa: E402
from beef_spread.passthrough import (  # noqa: E402
    cent_changes,
    cents_pass_through,
    cumulative_response,
    estimate_pass_through,
    log_changes,
    pass_through_table,
)
from beef_spread.real import CENTS_COLUMNS, CPI_SERIES, deflate_spreads, fill_gaps, load_cpi, trend_per_year  # noqa: E402
from beef_spread.spread import SHARE_COLUMNS, add_spreads, period_label, share_change, summary_by_period  # noqa: E402

RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "output"
PERIODS = ["1970-01", "1980-01", "1990-01", "2000-01", "2010-01", "2020-01"]
MAIN_LAG = 6
LAGS = [3, 6, 12]
SPLIT = "2000-01"
# Packing plants closed in the spring of 2020 and the retail value moved by more
# in 2020-05 and 2020-07 than in any other month since 1970. One row of the
# pass through table leaves out the retail changes of that year.
UNUSUAL_YEAR = 2020


def samples(index: pd.PeriodIndex) -> dict[str, pd.Series]:
    split = pd.Period(SPLIT, freq="M")
    return {
        "all months": pd.Series(True, index=index),
        "1970 to 1999": pd.Series(index < split, index=index),
        "2000 onward": pd.Series(index >= split, index=index),
        f"all months except {UNUSUAL_YEAR}": pd.Series(index.year != UNUSUAL_YEAR, index=index),
    }


def figure_values(spreads: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = spreads.index.to_timestamp()
    for column, label in [("retail", "Retail value"), ("wholesale", "Wholesale value"), ("net_farm", "Net farm value")]:
        ax.plot(x, spreads[column], label=label, linewidth=1.3)
    ax.set_ylabel("Cents per pound of retail equivalent")
    ax.set_title("Choice beef: value at three stages, monthly")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, "Source: USDA ERS Meat Price Spreads. Nominal cents.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig1_values.png", dpi=150)
    plt.close(fig)


def figure_shares(spreads: pd.DataFrame) -> None:
    yearly = spreads[SHARE_COLUMNS].groupby(spreads.index.year).mean() * 100
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.stackplot(
        yearly.index,
        yearly["farm_share"],
        yearly["packer_share"],
        yearly["retail_share"],
        labels=["Farm value", "Farm to wholesale spread", "Wholesale to retail spread"],
        alpha=0.85,
    )
    ax.set_ylim(0, 100)
    ax.set_xlim(yearly.index.min(), yearly.index.max())
    ax.set_ylabel("Percent of the retail value")
    ax.set_title("Where the retail beef dollar goes, yearly means")
    ax.legend(frameon=False, loc="lower left")
    fig.text(0.01, 0.01, "Source: USDA ERS Meat Price Spreads. The last year is incomplete.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig2_shares.png", dpi=150)
    plt.close(fig)


def figure_real(real: pd.DataFrame, base_month: str) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = real.index.to_timestamp()
    for column, label in [("retail", "Retail value"), ("wholesale", "Wholesale value"), ("net_farm", "Net farm value")]:
        ax.plot(x, real[column], label=label, linewidth=1.3)
    ax.set_ylim(bottom=0)
    ax.set_ylabel(f"{base_month} cents per pound of retail equivalent")
    ax.set_title("Choice beef: value at three stages in real terms, monthly")
    ax.legend(frameon=False, loc="lower left")
    ax.grid(alpha=0.3)
    fig.text(
        0.01,
        0.01,
        f"Sources: USDA ERS Meat Price Spreads; BLS consumer price index ({CPI_SERIES}) via FRED.",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig4_real_values.png", dpi=150)
    plt.close(fig)


def real_terms(spreads: pd.DataFrame, by_period: pd.DataFrame) -> dict:
    """Period table, chart and headline numbers in cents of the last month."""
    base_month = str(spreads.index.max())
    cpi, filled_months = fill_gaps(load_cpi(RAW / f"{CPI_SERIES}.csv").loc[str(spreads.index.min()) :])
    real = deflate_spreads(spreads, cpi, base_month)

    # Sanity checks: deflating keeps the identity and the shares, and changes nothing in the base month.
    parts = real["net_farm"] + real["farm_to_wholesale"] + real["wholesale_to_retail"]
    assert np.allclose(parts, real["retail"], atol=1e-9)
    assert np.allclose(real[SHARE_COLUMNS], spreads[SHARE_COLUMNS], atol=1e-12)
    assert np.allclose(real.loc[base_month, CENTS_COLUMNS], spreads.loc[base_month, CENTS_COLUMNS])

    real[[*CENTS_COLUMNS, "cpi"]].to_csv(OUTPUT / "monthly_spreads_real.csv", float_format="%.4f")
    real_by_period = summary_by_period(real, PERIODS)
    real_by_period.insert(2, "wholesale", real.groupby([period_label(m, PERIODS) for m in real.index], sort=False)["wholesale"].mean())
    assert np.allclose(real_by_period[SHARE_COLUMNS], by_period[SHARE_COLUMNS], atol=1e-12)
    real_by_period.to_csv(OUTPUT / "summary_by_period_real.csv", float_format="%.4f")
    yearly = real[CENTS_COLUMNS].groupby(real.index.year).mean()
    yearly.index.name = "year"
    yearly.insert(0, "months", real.groupby(real.index.year).size())
    yearly.to_csv(OUTPUT / "yearly_real.csv", float_format="%.4f")
    figure_real(real, base_month)

    first, last = real_by_period.iloc[0], real_by_period.iloc[-1]
    nominal_first, nominal_last = by_period.iloc[0], by_period.iloc[-1]
    columns = ["retail", "net_farm", "farm_to_wholesale", "wholesale_to_retail", "farm_to_retail"]
    print()
    print(real_by_period.round(3).to_string())
    return {
        "base_month": base_month,
        "cpi_series": CPI_SERIES,
        "cpi_months_filled": [str(m) for m in filled_months],
        "price_level_ratio_first_to_last_month": round(float(cpi.iloc[-1] / cpi.iloc[0]), 4),
        "ratio_last_period_to_first_period_nominal": {c: round(float(nominal_last[c] / nominal_first[c]), 4) for c in columns},
        "ratio_last_period_to_first_period_real": {c: round(float(last[c] / first[c]), 4) for c in columns},
        "change_last_period_less_first_period_real_cents": {c: round(float(last[c] - first[c]), 2) for c in columns},
        "lowest_period_real": {
            c: {"first_month": str(real_by_period[c].idxmin()), "value": round(float(real_by_period[c].min()), 2)}
            for c in ["retail", "net_farm"]
        },
        "monthly_high_real": {
            c: {"month": str(real[c].idxmax()), "value": round(float(real[c].max()), 2)} for c in ["retail", "net_farm", "farm_to_retail"]
        },
        "monthly_low_real": {
            c: {"month": str(real[c].idxmin()), "value": round(float(real[c].min()), 2)} for c in ["retail", "net_farm", "farm_to_retail"]
        },
        "highest_years_real_retail": {str(k): round(float(v), 2) for k, v in yearly["retail"].nlargest(4).items()},
        "highest_years_real_net_farm": {str(k): round(float(v), 2) for k, v in yearly["net_farm"].nlargest(4).items()},
        "latest_year_real": {c: round(float(yearly[c].iloc[-1]), 2) for c in columns},
        "wholesale_to_retail_trend_real_cents_per_year": round(trend_per_year(real["wholesale_to_retail"]), 3),
        "wholesale_to_retail_trend_nominal_cents_per_year": round(trend_per_year(spreads["wholesale_to_retail"]), 3),
    }


def figure_response(response: pd.DataFrame, title: str) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for column, se, label in [("up", "se_up", "Farm value rises"), ("down", "se_down", "Farm value falls")]:
        ax.plot(response["months_after"], response[column], marker="o", label=label)
        ax.fill_between(
            response["months_after"],
            response[column] - 1.96 * response[se],
            response[column] + 1.96 * response[se],
            alpha=0.18,
        )
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_xlabel("Months after the change in the farm value")
    ax.set_ylabel("Cumulative elasticity of the retail value")
    ax.set_title(title)
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, "Bands are 1.96 Newey and West standard errors.", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUTPUT / "fig3_response.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    historical = load_historical(RAW / "choice_beef_historical.csv")
    current = load_current(RAW / "choice_beef_current.csv")
    gap = overlap_gap(historical, current)
    panel = combine(historical, current)
    spreads = add_spreads(panel)

    # Sanity checks: the three parts add up to the retail value in every month.
    parts = spreads["net_farm"] + spreads["farm_to_wholesale"] + spreads["wholesale_to_retail"]
    assert np.allclose(parts, spreads["retail"], atol=1e-9)
    assert np.allclose(spreads[SHARE_COLUMNS].sum(axis=1), 1.0, atol=1e-12)

    spreads.to_csv(OUTPUT / "monthly_spreads.csv", float_format="%.4f")
    by_period = summary_by_period(spreads, PERIODS)
    by_period.to_csv(OUTPUT / "summary_by_period.csv", float_format="%.4f")
    first, last = (PERIODS[0], "1979-12"), (PERIODS[-1], str(spreads.index.max()))
    change = share_change(spreads, first, last)
    assert abs(change.sum()) < 1e-12

    logs = log_changes(panel)
    cents = cent_changes(panel)
    results = []
    for name, mask in samples(logs.index).items():
        for lag in LAGS:
            results.append(("log", estimate_pass_through(logs, mask, name, lag)))
    for name, mask in samples(cents.index).items():
        results.append(("cents", estimate_pass_through(cents, mask, name, MAIN_LAG)))
    table = pass_through_table([r for _, r in results])
    table.insert(0, "units", [u for u, _ in results])
    table.to_csv(OUTPUT / "pass_through.csv", index=False, float_format="%.4f")

    main_fit = next(r for u, r in results if u == "log" and r.sample == "all months" and r.max_lag == MAIN_LAG)
    response = cumulative_response(main_fit)
    response.to_csv(OUTPUT / "cumulative_response.csv", index=False, float_format="%.4f")
    by_sample = []
    for u, r in results:
        if u == "log" and r.max_lag == MAIN_LAG:
            by_sample.append(cumulative_response(r).assign(sample=r.sample))
    pd.concat(by_sample).to_csv(OUTPUT / "cumulative_response_by_sample.csv", index=False, float_format="%.4f")

    mean_share = float(spreads["farm_share"].mean())
    symmetric = (main_fit.long_run_up + main_fit.long_run_down) / 2
    cents_main = next(r for u, r in results if u == "cents" and r.sample == "all months")
    headline = {
        "first_month": str(panel.index.min()),
        "last_month": str(panel.index.max()),
        "months": int(len(panel)),
        "months_from_current_file": int((panel["source"] == "current").sum()),
        "largest_gap_between_files_cents": round(float(gap.max()), 4),
        "farm_share_first_period": round(float(by_period["farm_share"].iloc[0]), 4),
        "farm_share_last_period": round(float(by_period["farm_share"].iloc[-1]), 4),
        "share_change_first_to_last_period": {k: round(float(v), 4) for k, v in change.items()},
        "farm_share_low": {"month": str(spreads["farm_share"].idxmin()), "value": round(float(spreads["farm_share"].min()), 4)},
        "farm_share_latest": round(float(spreads["farm_share"].iloc[-1]), 4),
        "mean_farm_share": round(mean_share, 4),
        "main_lag": MAIN_LAG,
        "elasticity_up": round(main_fit.long_run_up, 4),
        "elasticity_down": round(main_fit.long_run_down, 4),
        "asymmetry_p": round(main_fit.asym_p, 4),
        "same_month_up": round(main_fit.same_month_up, 4),
        "same_month_down": round(main_fit.same_month_down, 4),
        "implied_cents_per_cent_at_mean_share": round(cents_pass_through(symmetric, mean_share), 4),
        "cents_regression_up": round(cents_main.long_run_up, 4),
        "cents_regression_down": round(cents_main.long_run_down, 4),
        "largest_retail_log_changes": {str(k): round(float(v), 4) for k, v in logs["d_retail"].abs().nlargest(3).items()},
    }
    (OUTPUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")

    figure_values(spreads)
    real_headline = real_terms(spreads, by_period)
    headline["real_terms"] = real_headline
    (OUTPUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")
    figure_shares(spreads)
    figure_response(response, f"Retail response to a farm value change, {panel.index.min()} to {panel.index.max()}")

    pd.set_option("display.width", 200)
    print(by_period.round(3).to_string())
    print()
    print(table.round(3).to_string(index=False))
    print()
    print(response.round(3).to_string(index=False))
    print()
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
