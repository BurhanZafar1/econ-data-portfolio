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
import pandas as pd  # noqa: E402
from statsmodels.tsa.stattools import adfuller  # noqa: E402

from crush_margin.crosscheck import change_gap, check_months, load_pink_sheet  # noqa: E402
from crush_margin.data import load_prices  # noqa: E402
from crush_margin.margin import (  # noqa: E402
    BOARD,
    HIGH_MEAL,
    HIGH_OIL,
    LOW_OIL,
    ar1_half_life,
    change_decomposition,
    crush_margin,
    summary_by_period,
)

RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "output"
# The meal series jumps by a third in 2026-09 and barely moves in 2026-10, which
# produces the highest margins in the sample. Headline numbers are also reported
# with the sample ending the month before, so a reader can see how much rests on
# those two observations.
CAUTION_FROM = "2026-09"
STABLE_END = "2026-08"
PERIODS = ["1992-01", "2000-01", "2007-01", "2014-01", "2021-01"]
SENSITIVITY = {
    "board convention (44 lb meal, 11 lb oil)": BOARD,
    "low oil (44 lb meal, 10.5 lb oil)": LOW_OIL,
    "high oil (44 lb meal, 12 lb oil)": HIGH_OIL,
    "high meal (47.5 lb meal, 11 lb oil)": HIGH_MEAL,
}


def sanity_checks(prices: pd.DataFrame, margin: pd.DataFrame, shares: pd.Series) -> list[str]:
    """Plausibility checks; any failure stops the run."""
    failures = []
    if abs(shares.sum() - 1) > 1e-9:
        failures.append("variance shares do not sum to one")
    rebuilt = margin["meal_value"] + margin["oil_value"] - prices["soybeans"]
    if (rebuilt - margin["margin_usd_per_ton"]).abs().max() > 1e-9:
        failures.append("margin does not equal product value minus soybean cost")
    if not margin["oil_share_of_product_value_pct"].between(0, 100).all():
        failures.append("oil share of product value is outside 0 to 100 percent")
    return failures


def figures(margin: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.5))
    m = margin["margin_usd_per_bushel"]
    ax.plot(m.index, m, color="#1f4e79", linewidth=1.2, label="Monthly")
    ax.plot(m.index, m.rolling(12).mean(), color="#c0392b", linewidth=1.8, label="12 month average")
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_ylabel("USD per bushel of soybeans")
    ax.set_title("Gross soybean crush margin from IMF benchmark prices")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig1_crush_margin.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    s = margin["oil_share_of_product_value_pct"]
    ax.plot(s.index, s, color="#b7791f", linewidth=1.3)
    ax.axhline(s.mean(), color="black", linewidth=0.6, linestyle="--", label=f"Mean {s.mean():.0f} percent")
    ax.set_ylabel("Percent of product value")
    ax.set_title("Soybean oil share of the value of crush products")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig2_oil_share.png", dpi=150)
    plt.close(fig)


def second_source(prices: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Compare the IMF prices with the World Bank Pink Sheet in the two caution months."""
    pink = load_pink_sheet(RAW)
    months = [f"{m:%Y-%m}" for m in prices.loc[CAUTION_FROM:].index]
    tables, gaps = [], {}
    for name in prices.columns:
        gaps[name] = change_gap(prices[name], pink[name])
        table = check_months(gaps[name], STABLE_END, months)
        table.insert(0, "series", name)
        tables.append(table)
    check = pd.concat(tables, ignore_index=True)

    # The same margin formula on Pink Sheet prices, over the months both sources cover.
    pink_margin = crush_margin(pink.loc[prices.index.min() : prices.index.max()], BOARD)["margin_usd_per_bushel"]
    imf_margin = crush_margin(prices, BOARD)["margin_usd_per_bushel"]
    meal = check[check["series"] == "meal"].set_index("month")
    summary = {
        "source": "World Bank Commodity Price Data (Pink Sheet)",
        "meal_change_pct_imf": {m: round(float(meal.loc[m, "primary_change_pct"]), 1) + 0.0 for m in months},
        "meal_change_pct_pink_sheet": {m: round(float(meal.loc[m, "second_change_pct"]), 1) for m in months},
        "meal_gap_pp": {m: round(float(meal.loc[m, "gap_pp"]), 1) for m in months},
        "meal_history_max_abs_gap_pp": round(float(meal["history_max_abs_gap_pp"].iloc[0]), 1),
        "meal_history_max_abs_gap_month": f"{gaps['meal'].loc[:STABLE_END, 'gap_pp'].abs().idxmax():%Y-%m}",
        "meal_history_sd_gap_pp": round(float(meal["history_sd_gap_pp"].iloc[0]), 1),
        "meal_ratio_imf_to_pink_sheet": {
            f"{m:%Y-%m}": round(float(v), 3) for m, v in gaps["meal"].loc["2026-06":, "ratio"].items()
        },
        "correlation_of_monthly_changes_through_2026_08": {
            name: round(float(g.loc[:STABLE_END, "primary_change_pct"].corr(g.loc[:STABLE_END, "second_change_pct"])), 2)
            for name, g in gaps.items()
        },
        "pink_sheet_margin_usd_per_bushel": {
            f"{m:%Y-%m}": round(float(v), 2) for m, v in pink_margin.loc[STABLE_END:].items()
        },
        "pink_sheet_margin_max_usd_per_bushel": round(float(pink_margin.max()), 2),
        "pink_sheet_margin_max_month": f"{pink_margin.idxmax():%Y-%m}",
        "pink_sheet_margin_max_usd_per_bushel_through_2025": round(float(pink_margin.loc[:"2025-12"].max()), 2),
        "pink_sheet_margin_mean_2026_01_to_2026_08": round(float(pink_margin.loc["2026-01":STABLE_END].mean()), 2),
        "imf_margin_mean_2026_01_to_2026_08": round(float(imf_margin.loc["2026-01":STABLE_END].mean()), 2),
        "pink_sheet_margin_mean_usd_per_bushel": round(float(pink_margin.mean()), 3),
        "pink_sheet_margin_share_of_months_negative_pct": round(float(100 * (pink_margin < 0).mean()), 1),
        "correlation_of_margin_levels_through_2026_08": round(
            float(imf_margin.loc[:STABLE_END].corr(pink_margin.loc[:STABLE_END])), 2
        ),
    }

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    recent = slice("2024-01", None)
    axes[0].plot(prices.loc[recent].index, prices.loc[recent, "meal"], color="#1f4e79", linewidth=1.6, label="IMF (FRED PSMEAUSDM)")
    axes[0].plot(pink.loc[recent].index, pink.loc[recent, "meal"], color="#c0392b", linewidth=1.6, label="World Bank Pink Sheet")
    axes[0].set_ylabel("USD per metric ton")
    axes[0].set_title("Soybean meal price, two sources")
    axes[0].legend(frameon=False)
    g = gaps["meal"]["gap_pp"]
    axes[1].bar(g.index, g, width=25, color="#7f8c8d")
    axes[1].bar(g.loc[CAUTION_FROM:].index, g.loc[CAUTION_FROM:], width=25, color="#c0392b", label="2026-09 and 2026-10")
    axes[1].axhline(0, color="black", linewidth=0.6)
    axes[1].set_ylabel("Percentage points")
    axes[1].set_title("Monthly change in meal: IMF minus Pink Sheet")
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.grid(alpha=0.3)
        ax.tick_params(axis="x", labelrotation=30)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig3_second_source.png", dpi=150)
    plt.close(fig)
    return check, summary


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    prices = load_prices(RAW)
    margin = crush_margin(prices, BOARD)
    shares = change_decomposition(prices, BOARD)
    failures = sanity_checks(prices, margin, shares)
    if failures:
        raise SystemExit("sanity checks failed: " + "; ".join(failures))

    periods = summary_by_period(margin, PERIODS)
    ar1 = ar1_half_life(margin["margin_usd_per_bushel"])
    ar1_pre2021 = ar1_half_life(margin.loc[:"2020-12", "margin_usd_per_bushel"])
    adf = {
        label: float(adfuller(margin.loc[:end, "margin_usd_per_bushel"], regression="c", autolag="AIC", result_object=False)[1])
        for label, end in {"full_sample": None, "through_2020": "2020-12"}.items()
    }
    stable = margin.loc[:STABLE_END, "margin_usd_per_bushel"]
    sensitivity = pd.DataFrame(
        [
            {
                "yields": name,
                "mean_margin_usd_per_bushel": crush_margin(prices, y)["margin_usd_per_bushel"].mean(),
                "share_of_months_negative_pct": 100
                * (crush_margin(prices, y)["margin_usd_per_bushel"] < 0).mean(),
            }
            for name, y in SENSITIVITY.items()
        ]
    )

    pd.concat([prices, margin], axis=1).round(4).to_csv(OUTPUT / "monthly_margin.csv")
    periods.round(3).to_csv(OUTPUT / "summary_by_period.csv", index=False)
    sensitivity.round(3).to_csv(OUTPUT / "yield_sensitivity.csv", index=False)
    figures(margin)
    check, second = second_source(prices)
    check.round(3).to_csv(OUTPUT / "second_source_check.csv", index=False)

    m = margin["margin_usd_per_bushel"]
    headline = {
        "first_month": f"{margin.index.min():%Y-%m}",
        "last_month": f"{margin.index.max():%Y-%m}",
        "months": int(len(margin)),
        "mean_margin_usd_per_bushel": round(float(m.mean()), 3),
        "median_margin_usd_per_bushel": round(float(m.median()), 3),
        "share_of_months_negative_pct": round(float(100 * (m < 0).mean()), 1),
        "max_margin_usd_per_bushel": round(float(m.max()), 3),
        "max_margin_month": f"{m.idxmax():%Y-%m}",
        "min_margin_usd_per_bushel": round(float(m.min()), 3),
        "min_margin_month": f"{m.idxmin():%Y-%m}",
        "last_margin_usd_per_bushel": round(float(m.iloc[-1]), 3),
        "max_margin_usd_per_bushel_through_2026_08": round(float(stable.max()), 3),
        "max_margin_month_through_2026_08": f"{stable.idxmax():%Y-%m}",
        "meal_price_change_2026_09_pct": round(
            float(100 * (prices.loc[CAUTION_FROM + "-01", "meal"] / prices.loc[STABLE_END + "-01", "meal"] - 1)), 1
        ),
        "variance_share_of_monthly_change": {k: round(float(v), 3) for k, v in shares.items()},
        "variance_share_of_monthly_change_through_2026_08": {
            k: round(float(v), 3) for k, v in change_decomposition(prices.loc[:STABLE_END], BOARD).items()
        },
        "adf_p_value": {k: round(v, 3) for k, v in adf.items()},
        "ar1_full_sample": {k: round(v, 3) for k, v in ar1.items()},
        "ar1_through_2020": {k: round(v, 3) for k, v in ar1_pre2021.items()},
        "second_source_check": second,
    }
    (OUTPUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(headline, indent=2))
    print(periods.round(2).to_string(index=False))
    print(sensitivity.round(2).to_string(index=False))
    print(check.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
