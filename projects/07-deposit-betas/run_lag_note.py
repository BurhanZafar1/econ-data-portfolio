"""Compare the regression betas with the cycle betas when the lag length is 3, 6 and 9.

    python run_lag_note.py

Reads only files that ``run.py`` has already written, ``output/pass_through_all.csv``,
``output/cycle_betas.csv`` and ``output/monthly_panel.csv``, so it downloads nothing
and fits nothing. Those
files are rounded to four decimals, which is the precision of every number here.

The up beta of the main sample (2021-05 to 2026-10) is set beside the 2022-2023
hiking cycle and the down beta beside the 2024-2025 cutting cycle, because those
are the two full cycles inside that sample.

Writes to output/:
    lag_sensitivity.csv            every product, lag length and direction
    lag_sensitivity_range.csv      how far each beta moves across the lag lengths
    lag_sensitivity_asymmetry.csv  the up minus down test at each lag length
    lag_sensitivity_headline.json  the numbers quoted in the README
    fig3_lag_sensitivity.png
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from deposit_beta import report  # noqa: E402
from deposit_beta.data import PRODUCTS  # noqa: E402
from deposit_beta.lag_sensitivity import asymmetry_by_lag, lag_comparison, lag_range  # noqa: E402

OUTPUT = ROOT / "output"
SAMPLE = "fdic_2021_method"
HIKE_CYCLE = "2022-2023 hikes"
CUT_CYCLE = "2024-2025 cuts"
EXPECTED_LAGS = [3, 6, 9]
MOVE = 0.05  # a monthly change in the funds rate larger than this counts as a Fed move


def funds_rate_moves(panel: pd.DataFrame, nobs: int) -> dict[str, float]:
    """Months and size of funds rate rises and falls over the last ``nobs`` months of the panel."""
    change = panel["fedfunds"].diff().iloc[-nobs:]
    return {
        "first_month": str(change.index[0]),
        "last_month": str(change.index[-1]),
        "months_up": int((change > MOVE).sum()),
        "months_down": int((change < -MOVE).sum()),
        "points_up": round(float(change[change > MOVE].sum()), 2),
        "points_down": round(float(change[change < -MOVE].sum()), 2),
    }


def main() -> None:
    pass_through = pd.read_csv(OUTPUT / "pass_through_all.csv")
    cycles = pd.read_csv(OUTPUT / "cycle_betas.csv")
    panel = pd.read_csv(OUTPUT / "monthly_panel.csv", index_col="month")

    comparison = lag_comparison(pass_through, cycles, SAMPLE, HIKE_CYCLE, CUT_CYCLE)
    if sorted(comparison["max_lag"].unique()) != EXPECTED_LAGS:
        raise SystemExit(f"expected lag lengths {EXPECTED_LAGS} in pass_through_all.csv")
    if set(comparison["product"]) != set(PRODUCTS):
        raise SystemExit("pass_through_all.csv does not hold the four products")
    ranges = lag_range(comparison)
    asymmetry = asymmetry_by_lag(pass_through, SAMPLE)

    comparison.round(4).to_csv(OUTPUT / "lag_sensitivity.csv", index=False)
    ranges.round(4).to_csv(OUTPUT / "lag_sensitivity_range.csv", index=False)
    asymmetry.round(4).to_csv(OUTPUT / "lag_sensitivity_asymmetry.csv", index=False)
    report.plot_lag_sensitivity(comparison, OUTPUT / "fig3_lag_sensitivity.png")

    up, down = (ranges[ranges["direction"] == d].set_index("product") for d in ("up", "down"))
    headline = {
        "sample": SAMPLE,
        "nobs": int(comparison["nobs"].iloc[0]),
        "funds_rate_moves": funds_rate_moves(panel, int(comparison["nobs"].iloc[0])),
        "coefficients_by_lag": {
            str(k): int(n - d) for k, n, d in comparison[["max_lag", "nobs", "dof"]].drop_duplicates().itertuples(index=False)
        },
        "up_range_max": round(float(up["range"].max()), 4),
        "up_largest_abs_gap_to_cycle": round(float(up["largest_abs_gap"].max()), 4),
        "up_cycle_beta_inside_every_interval": {p: bool(up.loc[p, "inside_all"]) for p in PRODUCTS},
        "down_range_max": round(float(down["range"].max()), 4),
        "down_range_max_product": str(down["range"].idxmax()),
        "down_largest_abs_gap_to_cycle": round(float(down["largest_abs_gap"].max()), 4),
        "down_cycle_beta_inside_every_interval": {p: bool(down.loc[p, "inside_all"]) for p in PRODUCTS},
        "down_se_over_up_se": {
            str(k): round(float(v), 2)
            for k, v in (
                comparison[comparison["direction"] == "down"].groupby("max_lag")["se"].mean()
                / comparison[comparison["direction"] == "up"].groupby("max_lag")["se"].mean()
            ).items()
        },
        "asymmetry_verdicts_agree": {r.product: bool(r.verdicts_agree) for r in asymmetry.itertuples()},
    }
    (OUTPUT / "lag_sensitivity_headline.json").write_text(json.dumps(headline, indent=2) + "\n", encoding="utf-8")

    columns = ["product", "max_lag", "direction", "regression_beta", "se", "ci_low", "ci_high", "cycle_beta",
               "gap_in_se", "cycle_beta_last_move", "gap_last_move_in_se"]
    print(comparison[columns].round(3).to_string(index=False))
    print(ranges.round(3).to_string(index=False))
    print(asymmetry.round(3).to_string(index=False))
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
