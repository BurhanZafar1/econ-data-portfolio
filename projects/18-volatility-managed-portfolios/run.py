"""Replicate Table I, Panel A of Moreira and Muir (2017) for the six factors in the French library,
then repeat the regression on the months after the paper's sample, with the constant c fixed
at the end of that sample and with c reset each January from earlier data, and with the
position sized by a variance or a volatility target in place of c, and with a cap on the weight.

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

from volman.cap import apply_cap, binding_share
from volman.managed import alpha_regression, managed_returns, realized_variance, sharpe_ratio
from volman.oos import _summary, reset_sample, split_sample
from volman.paper import END, FACTORS, TABLE1_PANEL_A
from volman.target import managed_returns_target, variance_ratio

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


def out_of_sample_table(monthly: pd.DataFrame, daily: pd.DataFrame, cut=END) -> pd.DataFrame:
    """One row per factor: the regression on the months after `cut`, with c set on the months up to it."""
    rows = []
    for factor in FACTORS:
        res = split_sample(monthly[factor], realized_variance(daily[factor]), cut)
        a, b = res["in"], res["out"]
        rows.append({
            "factor": factor,
            "first_month": b["first_month"], "last_month": b["last_month"], "n": b["n"],
            "c": res["c"],
            "alpha": b["alpha"], "alpha_se": b["alpha_se"], "alpha_low": b["alpha_low"], "alpha_high": b["alpha_high"],
            "alpha_t": b["alpha_t"], "beta": b["beta"], "r2": b["r2"], "rmse": b["rmse"],
            "appraisal": b["appraisal"],
            "sharpe_original": b["sharpe_original"], "sharpe_managed": b["sharpe_managed"],
            "sd_original": b["sd_original"], "sd_managed": b["sd_managed"],
            "weight_median": b["weight_median"], "weight_max": b["weight_max"],
            "n_in": a["n"], "alpha_in": a["alpha"], "alpha_t_in": a["alpha_t"], "appraisal_in": a["appraisal"],
            "sharpe_original_in": a["sharpe_original"], "sharpe_managed_in": a["sharpe_managed"],
            "weight_median_in": a["weight_median"],
            "expected_t": res["expected_t"], "gap": res["gap"],
        })
    return pd.DataFrame(rows).set_index("factor")


RULES = (("fixed", "Fixed in 2015-04", None), ("expanding", "Reset, all earlier months", None),
         ("trailing_240", "Reset, last 240 months", 240))


def reset_table(monthly: pd.DataFrame, daily: pd.DataFrame, cut=END) -> pd.DataFrame:
    """Three rows per factor: the months after `cut` with c fixed at the cut, reset each January
    from all earlier months, and reset each January from the 240 months before it."""
    rows = []
    for factor in FACTORS:
        rv = realized_variance(daily[factor])
        for rule, label, window in RULES:
            res = reset_sample(monthly[factor], rv, cut, window=window)
            b = res["fixed"] if rule == "fixed" else res["reset"]
            rows.append({
                "factor": factor, "rule": rule, "label": label, "n": b["n"],
                "c_first": res["c_fixed"] if rule == "fixed" else res["c_first"],
                "c_last": res["c_fixed"] if rule == "fixed" else res["c_last"],
                "alpha": b["alpha"], "alpha_se": b["alpha_se"], "alpha_low": b["alpha_low"], "alpha_high": b["alpha_high"],
                "alpha_t": b["alpha_t"], "beta": b["beta"], "appraisal": b["appraisal"],
                "sd_original": b["sd_original"], "sd_managed": b["sd_managed"],
                "sd_ratio": b["sd_managed"] / b["sd_original"],
                "weight_median": b["weight_median"], "weight_max": b["weight_max"],
                "sharpe_original": b["sharpe_original"], "sharpe_managed": b["sharpe_managed"],
            })
    return pd.DataFrame(rows).set_index(["factor", "rule"])


def reset_to_markdown(table: pd.DataFrame) -> str:
    lines = [
        "| Factor | Rule for c | c, 2015 | c, 2026 | Risk against the factor | Median weight | Largest weight "
        "| Alpha | 95 percent interval | t | Appraisal ratio |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for (factor, _), r in table.iterrows():
        lines.append(
            f"| {factor} | {r.label} | {r.c_first:.2f} | {r.c_last:.2f} | {r.sd_ratio:.2f} | {r.weight_median:.2f} "
            f"| {r.weight_max:.2f} | {r.alpha:.2f} | {r.alpha_low:.2f} to {r.alpha_high:.2f} | {r.alpha_t:.2f} "
            f"| {r.appraisal:.2f} |"
        )
    return "\n".join(lines) + "\n"


def reset_chart(table: pd.DataFrame, path: Path):
    """Risk of the managed factor against the original one after the cut, under each rule for c."""
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = np.arange(len(FACTORS))
    colors = {"fixed": "#1f4e79", "expanding": "#7f9fc0", "trailing_240": "#c55a11"}
    for i, (rule, label, _) in enumerate(RULES):
        values = [table.loc[(factor, rule), "sd_ratio"] for factor in FACTORS]
        ax.bar(x + (i - 1) * 0.26, values, width=0.26, color=colors[rule], label=label)
    ax.axhline(1, color="black", linewidth=0.8, linestyle=":")
    ax.set_xticks(x)
    ax.set_xticklabels(FACTORS)
    ax.set_ylabel("Standard deviation, managed over original")
    ax.set_title("Risk of the managed factor against the original, 2015-05 to 2026-10, by rule for c", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


TARGET_RULES = (("variance_all", "Variance target, all earlier months", 1.0, None),
                ("variance_240", "Variance target, last 240 months", 1.0, 240),
                ("volatility_all", "Volatility target, all earlier months", 0.5, None),
                ("volatility_240", "Volatility target, last 240 months", 0.5, 240))


def target_table(monthly: pd.DataFrame, daily: pd.DataFrame, cut=END) -> pd.DataFrame:
    """Four rows per factor: the months after `cut` with the weight set by a variance or a
    volatility target, the target being the factor's own monthly variance over all earlier
    months or over the 240 months before each January."""
    start = pd.Timestamp(cut) + pd.Timedelta(days=1)
    rows = []
    for factor in FACTORS:
        rv = realized_variance(daily[factor])
        lag = rv.shift(1).reindex(monthly[factor].dropna().index).loc[start:]
        for rule, label, power, window in TARGET_RULES:
            series = managed_returns_target(monthly[factor], rv, start, power=power, window=window)
            b = _summary(series)
            rows.append({
                "factor": factor, "rule": rule, "label": label, "n": b["n"],
                "target_sd_first": float(np.sqrt(series["target"].iloc[0])),
                "target_sd_last": float(np.sqrt(series["target"].iloc[-1])),
                "alpha": b["alpha"], "alpha_se": b["alpha_se"], "alpha_low": b["alpha_low"], "alpha_high": b["alpha_high"],
                "alpha_t": b["alpha_t"], "beta": b["beta"], "appraisal": b["appraisal"],
                "sd_original": b["sd_original"], "sd_managed": b["sd_managed"],
                "sd_ratio": b["sd_managed"] / b["sd_original"],
                "weight_mean": float(series["weight"].mean()),
                "weight_median": b["weight_median"], "weight_max": b["weight_max"],
                "sharpe_original": b["sharpe_original"], "sharpe_managed": b["sharpe_managed"],
                # Why a variance target holds more than one on average: the target over the mean
                # lagged realized variance, times the mean of the inverse over the inverse of the mean.
                "target_over_mean_rv": float(series["target"].mean() / lag.mean()),
                "mean_inverse_times_mean": float((1.0 / lag).mean() * lag.mean()),
                "variance_ratio_before": variance_ratio(monthly[factor], rv, end=cut),
                "variance_ratio_after": variance_ratio(monthly[factor], rv, start=start),
            })
    return pd.DataFrame(rows).set_index(["factor", "rule"])


def target_to_markdown(table: pd.DataFrame) -> str:
    lines = [
        "| Factor | Rule | Target, percent a month, 2015 | 2026 | Risk against the factor | Mean weight | Median weight "
        "| Largest weight | Alpha | 95 percent interval | t | Appraisal ratio | Sharpe, original | Sharpe, managed |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for (factor, _), r in table.iterrows():
        lines.append(
            f"| {factor} | {r.label} | {r.target_sd_first:.2f} | {r.target_sd_last:.2f} | {r.sd_ratio:.2f} "
            f"| {r.weight_mean:.2f} | {r.weight_median:.2f} | {r.weight_max:.2f} | {r.alpha:.2f} "
            f"| {r.alpha_low:.2f} to {r.alpha_high:.2f} | {r.alpha_t:.2f} | {r.appraisal:.2f} "
            f"| {r.sharpe_original:.2f} | {r.sharpe_managed:.2f} |"
        )
    return "\n".join(lines) + "\n"


def target_chart(reset: pd.DataFrame, target: pd.DataFrame, path: Path):
    """Risk of the managed factor against the original after the cut: two rules for c and two targets."""
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = np.arange(len(FACTORS))
    bars = ((reset, "fixed", "c fixed in 2015-04", "#1f4e79"),
            (reset, "trailing_240", "c reset, last 240 months", "#7f9fc0"),
            (target, "variance_all", "Variance target, all earlier months", "#c55a11"),
            (target, "volatility_all", "Volatility target, all earlier months", "#f0b27a"))
    for i, (table, rule, label, color) in enumerate(bars):
        values = [table.loc[(factor, rule), "sd_ratio"] for factor in FACTORS]
        ax.bar(x + (i - 1.5) * 0.2, values, width=0.2, color=color, label=label)
    ax.axhline(1, color="black", linewidth=0.8, linestyle=":")
    ax.set_xticks(x)
    ax.set_xticklabels(FACTORS)
    ax.set_ylabel("Standard deviation, managed over original")
    ax.set_title("Risk of the managed factor against the original, 2015-05 to 2026-10, by sizing rule", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


CAPS = (("none", None), ("1", 1.0), ("1.5", 1.5), ("5", 5.0))
CAP_RULES = (("fixed", "c fixed in 2015-04"), ("volatility_all", "Volatility target, all earlier months"))


def cap_table(monthly: pd.DataFrame, daily: pd.DataFrame, cut=END) -> pd.DataFrame:
    """Four rows per factor and rule: the months after `cut` with no cap on the weight and with
    a cap of 1, 1.5 and 5, for c fixed at the cut and for the volatility target from all earlier
    months. For the fixed c rule `bind_share_in` is the share of the months up to the cut in
    which the same cap would have been binding."""
    start = pd.Timestamp(cut) + pd.Timedelta(days=1)
    rows = []
    for factor in FACTORS:
        rv = realized_variance(daily[factor])
        inside = managed_returns(monthly[factor], rv, end=cut)
        series = {
            "fixed": managed_returns(monthly[factor], rv, start=start, c=inside.attrs["c"]),
            "volatility_all": managed_returns_target(monthly[factor], rv, start, power=0.5),
        }
        for rule, label in CAP_RULES:
            for cap_label, cap in CAPS:
                capped = apply_cap(series[rule], cap)
                b = _summary(capped)
                rows.append({
                    "factor": factor, "rule": rule, "cap": cap_label, "label": label, "n": b["n"],
                    "bind_months": int(capped["binds"].sum()), "bind_share": binding_share(capped),
                    "bind_share_in": binding_share(apply_cap(inside, cap)) if rule == "fixed" else np.nan,
                    "alpha": b["alpha"], "alpha_se": b["alpha_se"], "alpha_low": b["alpha_low"], "alpha_high": b["alpha_high"],
                    "alpha_t": b["alpha_t"], "beta": b["beta"], "appraisal": b["appraisal"],
                    "sd_original": b["sd_original"], "sd_managed": b["sd_managed"],
                    "sd_ratio": b["sd_managed"] / b["sd_original"],
                    "weight_mean": float(capped["weight"].mean()),
                    "weight_median": b["weight_median"], "weight_max": b["weight_max"],
                    "sharpe_original": b["sharpe_original"], "sharpe_managed": b["sharpe_managed"],
                })
    return pd.DataFrame(rows).astype({"cap": str}).set_index(["factor", "rule", "cap"])


def cap_to_markdown(table: pd.DataFrame) -> str:
    """One row per factor and rule. A cap of 5 is left out of the columns when it never binds."""
    lines = [
        "| Factor | Rule | Months above 1, percent | Above 1.5 | Above 5 | Risk against the factor, no cap | Cap 1 | Cap 1.5 "
        "| Sharpe, original | Sharpe, managed, no cap | Cap 1 | Cap 1.5 | t, no cap | Cap 1 | Cap 1.5 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for factor in FACTORS:
        for rule, label in CAP_RULES:
            r = {cap: table.loc[(factor, rule, cap)] for cap, _ in CAPS}
            lines.append(
                f"| {factor} | {label} | {100 * r['1'].bind_share:.0f} | {100 * r['1.5'].bind_share:.0f} "
                f"| {100 * r['5'].bind_share:.0f} | {r['none'].sd_ratio:.2f} | {r['1'].sd_ratio:.2f} | {r['1.5'].sd_ratio:.2f} "
                f"| {r['none'].sharpe_original:.2f} | {r['none'].sharpe_managed:.2f} | {r['1'].sharpe_managed:.2f} "
                f"| {r['1.5'].sharpe_managed:.2f} | {r['none'].alpha_t:.2f} | {r['1'].alpha_t:.2f} | {r['1.5'].alpha_t:.2f} |"
            )
    return "\n".join(lines) + "\n"


def cap_chart(table: pd.DataFrame, path: Path):
    """Share of the months after the cut in which a cap of 1 or 1.5 binds, under the two rules."""
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = np.arange(len(FACTORS))
    bars = (("fixed", "1", "c fixed in 2015-04, cap 1", "#1f4e79"),
            ("fixed", "1.5", "c fixed in 2015-04, cap 1.5", "#7f9fc0"),
            ("volatility_all", "1", "Volatility target, cap 1", "#c55a11"),
            ("volatility_all", "1.5", "Volatility target, cap 1.5", "#f0b27a"))
    for i, (rule, cap, label, color) in enumerate(bars):
        values = [100 * table.loc[(factor, rule, cap), "bind_share"] for factor in FACTORS]
        ax.bar(x + (i - 1.5) * 0.2, values, width=0.2, color=color, label=label)
    ax.set_xticks(x)
    ax.set_xticklabels(FACTORS)
    ax.set_ylabel("Months in which the cap binds, percent")
    ax.set_title("How often a cap on the weight binds, 2015-05 to 2026-10, by sizing rule", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def oos_to_markdown(table: pd.DataFrame) -> str:
    lines = [
        "| Factor | Months | Alpha | 95 percent interval | t | t expected | Gap | Appraisal ratio | In sample "
        "| Sharpe, original | Sharpe, managed |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for factor, r in table.iterrows():
        lines.append(
            f"| {factor} | {r.n} | {r.alpha:.2f} | {r.alpha_low:.2f} to {r.alpha_high:.2f} | {r.alpha_t:.2f} "
            f"| {r.expected_t:.2f} | {r.gap:.2f} | {r.appraisal:.2f} | {r.appraisal_in:.2f} "
            f"| {r.sharpe_original:.2f} | {r.sharpe_managed:.2f} |"
        )
    return "\n".join(lines) + "\n"


def oos_chart(table: pd.DataFrame, path: Path):
    """The t statistic after the cut beside the one expected if the earlier effect had continued."""
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = np.arange(len(table))
    n_ratio = table["n"] / table["n_in"]
    ax.errorbar(x - 0.12, table["expected_t"], yerr=1.96 * np.sqrt(1 + n_ratio), fmt="s", color="#c55a11",
                capsize=3, label="Expected if the effect up to 2015-04 had continued, with 95 percent band")
    ax.plot(x + 0.12, table["alpha_t"], "o", color="#1f4e79", label="Observed, 2015-05 to 2026-10")
    ax.axhline(0, color="black", linewidth=0.8)
    for level in (-1.96, 1.96):
        ax.axhline(level, color="grey", linewidth=0.6, linestyle=":")
    ax.set_xticks(x)
    ax.set_xticklabels(table.index)
    ax.set_ylabel("t statistic of the alpha")
    ax.set_title("Volatility managed factors after the paper's sample, c fixed at its value up to 2015-04", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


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
    oos = out_of_sample_table(monthly, daily)
    oos.to_csv(OUT / "table2_out_of_sample.csv", float_format="%.4f")
    (OUT / "table2_out_of_sample.md").write_text(oos_to_markdown(oos))
    oos_chart(oos, OUT / "fig2_out_of_sample_t.png")
    reset = reset_table(monthly, daily)
    reset.to_csv(OUT / "table3_reset_c.csv", float_format="%.4f")
    (OUT / "table3_reset_c.md").write_text(reset_to_markdown(reset))
    reset_chart(reset, OUT / "fig3_risk_by_rule.png")
    target = target_table(monthly, daily)
    target.to_csv(OUT / "table4_target.csv", float_format="%.4f")
    (OUT / "table4_target.md").write_text(target_to_markdown(target))
    target_chart(reset, target, OUT / "fig4_risk_by_target.png")
    caps = cap_table(monthly, daily)
    caps.to_csv(OUT / "table5_cap.csv", float_format="%.4f")
    (OUT / "table5_cap.md").write_text(cap_to_markdown(caps))
    cap_chart(caps, OUT / "fig5_cap_binding.png")
    show = table[["n", "alpha", "alpha_paper", "alpha_se", "alpha_se_paper", "alpha_t",
                  "sharpe_original", "sharpe_managed", "weight_median", "weight_share_above_3", "weight_max", "weight_max_month"]]
    print(show.round(2).to_string())
    print(oos.drop(columns=["first_month", "last_month"]).round(2).T.to_string())
    print(reset.drop(columns=["label"]).round(2).to_string())
    print(target.drop(columns=["label"]).round(2).to_string())
    print(caps.drop(columns=["label"]).round(2).to_string())


if __name__ == "__main__":
    main()
