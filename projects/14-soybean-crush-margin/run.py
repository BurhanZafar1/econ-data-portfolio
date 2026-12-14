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
import statsmodels.api as sm  # noqa: E402
from statsmodels.tsa.stattools import adfuller  # noqa: E402

from crush_margin.biofuel import (  # noqa: E402
    change_regression,
    changes,
    compare,
    lead_lag,
    load_biomass_diesel,
    per_day,
)
from crush_margin.breaks import (  # noqa: E402
    ANDREWS_CRITICAL_VALUES,
    DEFAULT_TRIM,
    bootstrap_break_month,
    bootstrap_sup_f,
    sup_f_break,
)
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
from crush_margin.real import CPI_SERIES, deflate, fill_gaps, load_cpi  # noqa: E402
from crush_margin.volatility import (  # noqa: E402
    DEFAULT_BLOCK,
    DEFAULT_DRAWS,
    annualized_volatility,
    decade_label,
    equal_variance_test,
    first_autocorrelation,
    load_crops,
    log_returns,
    volatility_by_decade,
    volatility_ratio_interval,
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
PRE_END = "2020-12"  # last month of the period the README calls stable
POST_START = "2021-01"
BREAK_REPS = 1999  # bootstrap draws for the break test
BREAK_SEED = 20261211
BIOFUEL_PERIODS = {"2011-01 to 2020-12": ("2011-01", "2020-12"), "2021-01 onward": ("2021-01", None)}
BIOFUEL_SHIFTS = [-12, -6, -3, 0, 3, 6, 12]
WIDE_TRIM = 0.10  # second trimming share, to see whether the date sits on the edge of the window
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


def adf_p(series: pd.Series) -> float:
    return float(adfuller(series, regression="c", autolag="AIC", result_object=False)[1])


def trend_per_year(series: pd.Series) -> dict[str, float]:
    """Least squares slope of a monthly series on time in years, with Newey-West errors (12 lags)."""
    years = np.arange(len(series)) / 12
    fit = sm.OLS(series.to_numpy(dtype=float), sm.add_constant(years)).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    return {"slope": float(fit.params[1]), "se": float(fit.bse[1]), "p_value": float(fit.pvalues[1])}


def real_terms(margin: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Repeat the period table and the persistence numbers in dollars of the last month."""
    nominal = margin["margin_usd_per_bushel"]
    base = f"{margin.index.max():%Y-%m}"
    cpi, filled_months = fill_gaps(load_cpi(RAW).loc[margin.index.min() : margin.index.max()])
    real = deflate(nominal, cpi, base)
    if abs(real.iloc[-1] - nominal.iloc[-1]) > 1e-12:
        raise SystemExit("sanity checks failed: real and nominal margin differ in the base month")
    if not (real.loc[: margin.index[-2]] > nominal.loc[: margin.index[-2]]).mean() > 0.95:
        raise SystemExit("sanity checks failed: earlier dollars should be worth more than base month dollars")

    in_real = margin.copy()
    in_real["margin_usd_per_bushel"] = real
    keep = ["period", "months", "mean_margin_usd_per_bushel", "sd_margin_usd_per_bushel",
            "min_margin_usd_per_bushel", "max_margin_usd_per_bushel"]
    table = summary_by_period(in_real, PERIODS)[keep].rename(
        columns={c: c.replace("margin_usd", "real_margin_usd") for c in keep}
    )
    table.insert(2, "mean_nominal_margin_usd_per_bushel", summary_by_period(margin, PERIODS)["mean_margin_usd_per_bushel"])

    pre, post = real.loc[:PRE_END], real.loc[POST_START:]
    pre_nominal, post_nominal = nominal.loc[:PRE_END], nominal.loc[POST_START:]
    post_stable = real.loc[POST_START:STABLE_END]
    summary = {
        "deflator": f"{CPI_SERIES} (CPI for All Urban Consumers, all items, seasonally adjusted)",
        "base_month": base,
        "cpi_months_filled_by_interpolation": [f"{m:%Y-%m}" for m in filled_months],
        "price_level_ratio_base_to_first_month": round(float(cpi.iloc[-1] / cpi.iloc[0]), 3),
        "mean_real_margin_1992_to_2020": round(float(pre.mean()), 3),
        "mean_nominal_margin_1992_to_2020": round(float(pre_nominal.mean()), 3),
        "mean_real_margin_since_2021": round(float(post.mean()), 3),
        "mean_real_margin_2021_01_to_2026_08": round(float(post_stable.mean()), 3),
        "ratio_of_means_since_2021_to_before_real": round(float(post.mean() / pre.mean()), 2),
        "ratio_of_means_since_2021_to_before_nominal": round(float(post_nominal.mean() / pre_nominal.mean()), 2),
        "ratio_of_means_2021_01_to_2026_08_to_before_real": round(float(post_stable.mean() / pre.mean()), 2),
        "max_real_margin_1992_to_2020": round(float(pre.max()), 3),
        "max_real_margin_1992_to_2020_month": f"{pre.idxmax():%Y-%m}",
        "months_since_2021_above_pre_2021_max_real": int((post > pre.max()).sum()),
        "months_since_2021_above_pre_2021_max_nominal": int((post_nominal > pre_nominal.max()).sum()),
        "months_2021_01_to_2026_08_above_pre_2021_max_real": int((post_stable > pre.max()).sum()),
        "max_real_margin_through_2026_08": round(float(real.loc[:STABLE_END].max()), 3),
        "max_real_margin_through_2026_08_month": f"{real.loc[:STABLE_END].idxmax():%Y-%m}",
        "trend_usd_per_bushel_per_year_1992_to_2020_nominal": {k: round(v, 4) for k, v in trend_per_year(pre_nominal).items()},
        "trend_usd_per_bushel_per_year_1992_to_2020_real": {k: round(v, 4) for k, v in trend_per_year(pre).items()},
        "adf_p_value": {"full_sample": round(adf_p(real), 3), "through_2020": round(adf_p(pre), 3)},
        "ar1_full_sample": {k: round(v, 3) for k, v in ar1_half_life(real).items()},
        "ar1_through_2020": {k: round(v, 3) for k, v in ar1_half_life(pre).items()},
    }

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(nominal.index, nominal.rolling(12).mean(), color="#7f8c8d", linewidth=1.5, label="Nominal, 12 month average")
    ax.plot(real.index, real, color="#1f4e79", linewidth=0.8, alpha=0.45, label=f"Real ({base} dollars), monthly")
    ax.plot(real.index, real.rolling(12).mean(), color="#c0392b", linewidth=1.8, label="Real, 12 month average")
    ax.axhline(pre.mean(), color="black", linewidth=0.7, linestyle="--", label=f"Real mean 1992 to 2020: {pre.mean():.2f}")
    ax.set_ylabel("USD per bushel of soybeans")
    ax.set_title("Gross soybean crush margin in nominal and real dollars")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig4_real_margin.png", dpi=150)
    plt.close(fig)

    monthly = pd.DataFrame({"cpi": cpi, "real_margin_usd_per_bushel": real})
    return table, monthly, summary


def ym(month: pd.Timestamp) -> str:
    return f"{month:%Y-%m}"


def level_break(nominal: pd.Series, real: pd.Series) -> tuple[pd.DataFrame, dict]:
    """Sup F test for one break in the margin level at an unknown month."""
    samples = {"full sample": None, f"through {STABLE_END}": STABLE_END, f"through {PRE_END}": PRE_END}
    rows, paths = [], {}
    for dollars, series in {"nominal": nominal, "real": real}.items():
        for label, end in samples.items():
            s = series.loc[:end]
            test = sup_f_break(s, ar_lags=1)
            wild = bootstrap_sup_f(s, ar_lags=1, reps=BREAK_REPS, scheme="wild", seed=BREAK_SEED)
            iid = bootstrap_sup_f(s, ar_lags=1, reps=BREAK_REPS, scheme="iid", seed=BREAK_SEED)
            where = bootstrap_break_month(s, reps=BREAK_REPS, scheme="wild", seed=BREAK_SEED)
            wide = sup_f_break(s, ar_lags=1, trim=WIDE_TRIM)
            wide_p = bootstrap_sup_f(s, ar_lags=1, trim=WIDE_TRIM, reps=BREAK_REPS, scheme="wild", seed=BREAK_SEED)
            mean_step = sup_f_break(s, ar_lags=0)
            mean_step_p = bootstrap_sup_f(s, ar_lags=0, reps=BREAK_REPS, scheme="wild", seed=BREAK_SEED)
            if abs(wild["sup_f"] - test["sup_f"]) > 1e-9 or test["sup_f"] < 0:
                raise SystemExit("sanity checks failed: break test statistic is inconsistent")
            paths[(dollars, label)] = test["f_path"]
            rows.append(
                {
                    "dollars": dollars,
                    "sample": label,
                    "months_used": test["n_obs"],
                    "first_candidate": ym(test["first_candidate"]),
                    "last_candidate": ym(test["last_candidate"]),
                    "sup_f": test["sup_f"],
                    "break_month": ym(test["break_month"]),
                    "break_month_is_last_candidate": bool(test["break_month"] == test["last_candidate"]),
                    "lag_coefficient": test["persistence"],
                    "level_before": test["level_before"],
                    "level_after": test["level_after"],
                    "p_value_wild_bootstrap": wild["p_value"],
                    "critical_value_5pct_wild_bootstrap": wild["critical_value_5pct"],
                    "p_value_iid_bootstrap": iid["p_value"],
                    "above_andrews_5pct": bool(test["sup_f"] > ANDREWS_CRITICAL_VALUES[0.05]),
                    "above_andrews_1pct": bool(test["sup_f"] > ANDREWS_CRITICAL_VALUES[0.01]),
                    "break_month_range_90pct_low": ym(where["range_low"]),
                    "break_month_range_90pct_high": ym(where["range_high"]),
                    "share_of_simulated_dates_within_12_months": where["share_within_12_months"],
                    "trim_10pct_break_month": ym(wide["break_month"]),
                    "trim_10pct_last_candidate": ym(wide["last_candidate"]),
                    "trim_10pct_sup_f": wide["sup_f"],
                    "trim_10pct_p_value_wild_bootstrap": wide_p["p_value"],
                    "mean_step_break_month": ym(mean_step["break_month"]),
                    "mean_step_p_value_wild_bootstrap": mean_step_p["p_value"],
                }
            )
    table = pd.DataFrame(rows)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    styles = {
        ("nominal", f"through {STABLE_END}"): ("#1f4e79", "-"),
        ("real", f"through {STABLE_END}"): ("#c0392b", "-"),
        ("nominal", f"through {PRE_END}"): ("#1f4e79", ":"),
        ("real", f"through {PRE_END}"): ("#c0392b", ":"),
    }
    for key, (color, style) in styles.items():
        ax.plot(paths[key].index, paths[key], color=color, linestyle=style, linewidth=1.5, label=f"{key[0].capitalize()}, {key[1]}")
    ax.axhline(ANDREWS_CRITICAL_VALUES[0.05], color="black", linewidth=0.7, linestyle="--",
               label=f"Large sample 5 percent value for the highest point: {ANDREWS_CRITICAL_VALUES[0.05]}")
    ax.set_ylabel("F statistic for a step in the level")
    ax.set_xlabel("First month of the new level")
    ax.set_title("Where a single break in the crush margin level fits best")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig5_break_test.png", dpi=150)
    plt.close(fig)

    summary = {
        "model": "AR(1) with one step in the intercept at an unknown month; sup F over candidate months",
        "trim_share_each_end": DEFAULT_TRIM,
        "andrews_2003_critical_values_one_restriction": {f"{int(100 * k)}pct": v for k, v in ANDREWS_CRITICAL_VALUES.items()},
        "bootstrap_reps": BREAK_REPS,
        "bootstrap_seed": BREAK_SEED,
        "results": [
            {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()} for row in rows
        ],
    }
    return table, summary


def biofuel_link(margin: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Set the oil share of product value against US biomass based diesel production (EIA)."""
    fuel = load_biomass_diesel(RAW)
    months = fuel.index.intersection(margin.index)
    if len(months) < 120 or not months.equals(pd.date_range(months.min(), months.max(), freq="MS")):
        raise SystemExit("sanity checks failed: the EIA and price samples do not overlap in one unbroken run")
    fuel = fuel.loc[months]
    share = margin.loc[months, "oil_share_of_product_value_pct"]
    production = per_day(fuel["biomass_diesel"]).rename("production_million_gallons_per_day")
    d = changes(share, production)

    rows = []
    whole = compare(share, production)
    rows.append({"sample": f"{ym(months.min())} to {ym(months.max())}", **whole})
    for label, (start, end) in BIOFUEL_PERIODS.items():
        s, q, dd = share.loc[start:end], production.loc[start:end], d.loc[start:end]
        part = compare(s, q)
        # Changes over 12 months are sliced from the full sample, so the first year of a period is kept.
        part["change_months"] = int(len(dd))
        part["change_correlation"] = float(dd["share_change_pp"].corr(dd["production_change_pct"]))
        rows.append({"sample": label, **part})
    table = pd.DataFrame(rows)

    by_year = pd.DataFrame(
        {
            "months": share.groupby(share.index.year).size(),
            "mean_oil_share_of_product_value_pct": share.groupby(share.index.year).mean(),
            "production_million_gallons_per_day": fuel["biomass_diesel"].groupby(fuel.index.year).sum()
            / pd.Series(fuel.index.days_in_month, index=fuel.index).groupby(fuel.index.year).sum(),
            "renewable_diesel_share_of_production_pct": 100
            * fuel["renewable_diesel"].groupby(fuel.index.year).sum()
            / fuel["biomass_diesel"].groupby(fuel.index.year).sum(),
        }
    )
    by_year.index.name = "year"
    full_years = by_year[by_year["months"] == 12]
    yearly = full_years.diff().dropna()
    same_direction = int(
        (np.sign(yearly["mean_oil_share_of_product_value_pct"]) == np.sign(yearly["production_million_gallons_per_day"])).sum()
    )

    regression = change_regression(share, production)
    shifts = lead_lag(share, production, BIOFUEL_SHIFTS)
    summary = {
        "source": "US EIA Monthly Energy Review, Tables 10.4a and 10.4b (biodiesel plus renewable diesel fuel production)",
        "first_month": ym(months.min()),
        "last_month": ym(months.max()),
        "results": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()} for row in rows],
        "regression_of_12_month_share_change_on_12_month_pct_change_in_production": {
            k: (round(v, 4) if isinstance(v, float) else v) for k, v in regression.items()
        },
        "correlation_of_share_change_with_production_change_k_months_earlier": {
            str(k): round(v, 3) for k, v in shifts.items()
        },
        "full_years": int(len(full_years)),
        "year_to_year_changes": int(len(yearly)),
        "year_to_year_changes_in_the_same_direction": same_direction,
        "production_ratio_last_full_year_to_first_year": round(
            float(full_years["production_million_gallons_per_day"].iloc[-1] / full_years["production_million_gallons_per_day"].iloc[0]), 2
        ),
    }

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
    left = axes[0]
    left.plot(production.index, production.rolling(12).mean(), color="#1f4e79", linewidth=1.8)
    left.set_ylabel("Production, million gallons per day (12 month average)", color="#1f4e79")
    right = left.twinx()
    right.plot(share.index, share.rolling(12).mean(), color="#b7791f", linewidth=1.8)
    right.set_ylabel("Oil share of product value, percent (12 month average)", color="#b7791f")
    left.set_title("Levels: both end higher than they start")
    left.grid(alpha=0.3)
    early, late = d.loc[:PRE_END], d.loc[POST_START:]
    axes[1].scatter(early["production_change_pct"], early["share_change_pp"], s=14, color="#7f8c8d", label="2012 to 2020")
    axes[1].scatter(late["production_change_pct"], late["share_change_pp"], s=14, color="#c0392b", label="2021 onward")
    axes[1].axhline(0, color="black", linewidth=0.6)
    axes[1].axvline(0, color="black", linewidth=0.6)
    axes[1].set_xlabel("Change in production over 12 months (log percent)")
    axes[1].set_ylabel("Change in oil share over 12 months (points)")
    axes[1].set_title(f"Changes: correlation {whole['change_correlation']:.2f}")
    axes[1].legend(frameon=False)
    axes[1].grid(alpha=0.3)
    fig.suptitle("Soybean oil share of crush value and US biodiesel plus renewable diesel production", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig6_biofuel.png", dpi=150)
    plt.close(fig)
    return table, by_year, summary


def crop_volatility(soybeans: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Volatility of soybean, corn and wheat prices by decade, with one chart."""
    crops = load_crops(RAW)
    if not crops["soybeans"].equals(soybeans):
        raise SystemExit("the soybean series in the crop panel differs from the one behind the margin")
    table = volatility_by_decade(crops)
    returns = log_returns(crops)
    labels = pd.Series([decade_label(m) for m in returns.index], index=returns.index)
    decades = list(dict.fromkeys(labels))

    ratio_rows = []
    summary_crops = {}
    for crop in returns.columns:
        r = returns[crop]
        for earlier, later in zip(decades[:-1], decades[1:]):
            ratio = volatility_ratio_interval(r[labels == later], r[labels == earlier])
            ratio_rows.append({"crop": crop, "later": later, "earlier": earlier, **ratio})
        test = equal_variance_test(r, labels)
        by_decade = table[table["crop"] == crop].set_index("decade")["volatility_pct_per_year"]
        summary_crops[crop] = {
            "volatility_pct_per_year_whole_sample": round(annualized_volatility(r), 2),
            "first_autocorrelation_whole_sample": round(first_autocorrelation(r), 3),
            "most_volatile_decade": by_decade.idxmax(),
            "least_volatile_decade": by_decade.idxmin(),
            "equal_variance_across_decades_statistic": round(test["statistic"], 3),
            "equal_variance_across_decades_p_value": round(test["p_value"], 4),
            "largest_monthly_fall_pct": round(float(r.min()), 2),
            "largest_monthly_fall_month": ym(r.idxmin()),
            "largest_monthly_rise_pct": round(float(r.max()), 2),
            "largest_monthly_rise_month": ym(r.idxmax()),
        }
    ratios = pd.DataFrame(ratio_rows)
    summary = {
        "first_change_month": ym(returns.index.min()),
        "last_change_month": ym(returns.index.max()),
        "months": int(len(returns)),
        "bootstrap_block_months": DEFAULT_BLOCK,
        "bootstrap_draws": DEFAULT_DRAWS,
        "interval_level": 0.95,
        "crops": summary_crops,
        "correlation_of_monthly_changes": {
            f"{a}_{b}": round(float(returns[a].corr(returns[b])), 3)
            for a, b in [("soybeans", "corn"), ("soybeans", "wheat"), ("corn", "wheat")]
        },
        "ratios_with_interval_excluding_one": int(((ratios["interval_low"] > 1) | (ratios["interval_high"] < 1)).sum()),
        "ratios_compared": int(len(ratios)),
    }

    fig, ax = plt.subplots(figsize=(9, 4.8))
    colors = {"soybeans": "#1b6e4b", "corn": "#c98a00", "wheat": "#3b5ba9"}
    width = 0.26
    for i, crop in enumerate(returns.columns):
        part = table[table["crop"] == crop].set_index("decade").loc[decades]
        x = np.arange(len(decades)) + (i - 1) * width
        vol = part["volatility_pct_per_year"].to_numpy()
        err = np.vstack([vol - part["interval_low"].to_numpy(), part["interval_high"].to_numpy() - vol])
        ax.bar(x, vol, width=width * 0.92, color=colors[crop], label=crop.capitalize())
        ax.errorbar(x, vol, yerr=err, fmt="none", ecolor="#333333", elinewidth=1, capsize=3)
    first = table.set_index("decade")
    ticks = [
        f"{d}\n{first.loc[d, 'first_month'].iloc[0]} to {first.loc[d, 'last_month'].iloc[0]}" for d in decades
    ]
    ax.set_xticks(np.arange(len(decades)), ticks)
    ax.set_ylabel("Percent a year")
    ax.set_ylim(0, None)
    ax.set_title("Volatility of monthly average prices by decade, with 95 percent bootstrap intervals")
    ax.legend(frameon=False, ncol=3, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig7_crop_volatility.png", dpi=150)
    plt.close(fig)
    return table, ratios, summary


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

    real_periods, real_monthly, real = real_terms(margin)
    breaks, break_summary = level_break(margin["margin_usd_per_bushel"], real_monthly["real_margin_usd_per_bushel"])
    breaks.round(3).to_csv(OUTPUT / "break_test.csv", index=False)
    pd.concat([prices, margin, real_monthly], axis=1).round(4).to_csv(OUTPUT / "monthly_margin.csv")
    real_periods.round(3).to_csv(OUTPUT / "summary_by_period_real.csv", index=False)
    periods.round(3).to_csv(OUTPUT / "summary_by_period.csv", index=False)
    sensitivity.round(3).to_csv(OUTPUT / "yield_sensitivity.csv", index=False)
    figures(margin)
    biofuel, biofuel_years, biofuel_summary = biofuel_link(margin)
    biofuel.round(3).to_csv(OUTPUT / "biofuel_link.csv", index=False)
    biofuel_years.round(3).to_csv(OUTPUT / "biofuel_by_year.csv")
    volatility, volatility_ratios, volatility_summary = crop_volatility(prices["soybeans"])
    volatility.round(3).to_csv(OUTPUT / "crop_volatility_by_decade.csv", index=False)
    volatility_ratios.round(3).to_csv(OUTPUT / "crop_volatility_ratios.csv", index=False)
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
        "real_terms": real,
        "level_break": break_summary,
        "biofuel_link": biofuel_summary,
        "crop_volatility": volatility_summary,
    }
    (OUTPUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(headline, indent=2))
    print(periods.round(2).to_string(index=False))
    print(sensitivity.round(2).to_string(index=False))
    print(check.round(2).to_string(index=False))
    print(real_periods.round(2).to_string(index=False))
    print(breaks.round(3).T.to_string())
    print(biofuel.round(3).T.to_string())
    print(biofuel_years.round(2).to_string())
    print(volatility.round(2).to_string(index=False))
    print(volatility_ratios.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
