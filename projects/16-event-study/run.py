"""Check the event study functions on simulated data where the answer is known.

    python run.py

Downloads nothing. Every number comes from simulated returns (see
``src/event_study/simulate.py``), with the seed fixed below, so the output is the
same on every run.

Part 1, one event. How often the t test on a single CAR rejects at the 5 percent
level when there is no event effect, for several estimation and event window
lengths, with the exact variance and with the shortcut L * sigma^2.

Part 2, the average over 50 events. How often the cross sectional t test, the
Patell test and the BMP test reject at the 5 percent level, with and without an
abnormal return of 1 percent on the event day, and with and without a rise in
variance at the event.

Writes to output/:
    single_event_size.csv
    average_test_rejection.csv
    headline.json
    fig1_single_event_size.png
    fig2_average_tests.png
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

from event_study.cross_section import bmp_test, cross_sectional_test, patell_test  # noqa: E402
from event_study.simulate import Design, event_cars, simulate_events  # noqa: E402

OUTPUT = ROOT / "output"
SEED = 20261221
LEVEL = 0.05

SINGLE_EVENTS = 20_000
ESTIMATION_DAYS = [30, 60, 120, 250]
HALF_WINDOWS = [1, 5, 10, 20]  # event window is 2 * half + 1 days

REPS = 2_000
N_EVENTS = 50
EFFECT = 0.01
VARIANCE_RATIO = 2.0  # average event window variance relative to the estimation window
SCENARIOS = [
    ("no effect, variance unchanged", 0.0, 1.0),
    ("no effect, variance doubles on average", 0.0, VARIANCE_RATIO),
    ("1 percent effect, variance unchanged", EFFECT, 1.0),
    ("1 percent effect, variance doubles on average", EFFECT, VARIANCE_RATIO),
]


def monte_carlo_se(rate: float, n: int) -> float:
    return float(np.sqrt(rate * (1.0 - rate) / n))


def single_event_size(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for estimation_days in ESTIMATION_DAYS:
        for half in HALF_WINDOWS:
            design = Design(
                n_events=SINGLE_EVENTS, estimation_days=estimation_days, pre=half, post=half
            )
            data = simulate_events(design, rng)
            *_, exact_p, _ = event_cars(design, data)
            *_, simple_p, _ = event_cars(design, data, estimation_error=False)
            exact = float((exact_p < LEVEL).mean())
            simple = float((simple_p < LEVEL).mean())
            rows.append(
                {
                    "estimation_days": estimation_days,
                    "event_days": design.event_days,
                    "events": SINGLE_EVENTS,
                    "reject_exact": exact,
                    "reject_shortcut": simple,
                    "se_exact": monte_carlo_se(exact, SINGLE_EVENTS),
                    "se_shortcut": monte_carlo_se(simple, SINGLE_EVENTS),
                }
            )
    return pd.DataFrame(rows)


def average_tests(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for label, effect, variance_ratio in SCENARIOS:
        design = Design(
            n_events=N_EVENTS,
            abnormal_return=effect,
            event_sd_scale=float(np.sqrt(variance_ratio)),
            random_event_scale=variance_ratio != 1.0,
        )
        rejected = {"cross sectional t": 0, "Patell": 0, "BMP": 0}
        mean_car = 0.0
        for _ in range(REPS):
            cars, scars, _, dofs = event_cars(design, simulate_events(design, rng))
            mean_car += cars.mean()
            for result in (
                cross_sectional_test(cars),
                patell_test(scars, dofs),
                bmp_test(scars),
            ):
                rejected[result.name] += result.p_value < LEVEL
        for name, count in rejected.items():
            rate = count / REPS
            rows.append(
                {
                    "scenario": label,
                    "abnormal_return": effect,
                    "variance_ratio": variance_ratio,
                    "test": name,
                    "replications": REPS,
                    "reject": rate,
                    "se": monte_carlo_se(rate, REPS),
                    "mean_car": mean_car / REPS,
                }
            )
    return pd.DataFrame(rows)


def figure_single(table: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    colors = {30: "#b2182b", 60: "#ef8a62", 120: "#67a9cf", 250: "#2166ac"}
    for estimation_days, rows in table.groupby("estimation_days"):
        color = colors[estimation_days]
        ax.plot(rows["event_days"], 100 * rows["reject_shortcut"], "o--", color=color)
        ax.plot(
            rows["event_days"],
            100 * rows["reject_exact"],
            "o-",
            color=color,
            label=f"{estimation_days} estimation days",
        )
    ax.axhline(100 * LEVEL, color="black", linewidth=0.8)
    ax.set_xticks(sorted(table["event_days"].unique()))
    ax.set_xlabel("Days in the event window")
    ax.set_ylabel("Rejections at the 5 percent level, percent")
    ax.set_title(
        "One event, no effect: solid is the exact variance, dashed the shortcut\n"
        "(simulated returns, 20,000 events per point)",
        fontsize=10,
    )
    ax.legend(frameon=False, fontsize=9)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig1_single_event_size.png", dpi=150)
    plt.close(fig)


def figure_average(table: pd.DataFrame) -> None:
    tests = ["cross sectional t", "Patell", "BMP"]
    colors = ["#4d4d4d", "#b2182b", "#2166ac"]
    scenarios = [label for label, *_ in SCENARIOS]
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    width = 0.26
    for i, (name, color) in enumerate(zip(tests, colors)):
        rows = table[table["test"] == name].set_index("scenario").loc[scenarios]
        x = np.arange(len(scenarios)) + (i - 1) * width
        ax.bar(x, 100 * rows["reject"], width, color=color, label=name)
        for xi, value in zip(x, 100 * rows["reject"]):
            ax.text(xi, value + 1, f"{value:.0f}" if value >= 10 else f"{value:.1f}", ha="center", fontsize=8)
    ax.axhline(100 * LEVEL, color="black", linewidth=0.8)
    ax.set_xticks(np.arange(len(scenarios)))
    ax.set_xticklabels([s.replace(", ", ",\n") for s in scenarios], fontsize=8)
    ax.set_ylabel("Rejections at the 5 percent level, percent")
    ax.set_title(
        "Average over 50 events, three day window (simulated returns, 2,000 replications)",
        fontsize=10,
    )
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUTPUT / "fig2_average_tests.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    single = single_event_size(rng)
    average = average_tests(rng)
    single.round(4).to_csv(OUTPUT / "single_event_size.csv", index=False)
    average.round(5).to_csv(OUTPUT / "average_test_rejection.csv", index=False)
    figure_single(single)
    figure_average(average)

    worst = single.loc[single["reject_shortcut"].idxmax()]
    usual = single[(single["estimation_days"] == 120) & (single["event_days"] == 3)].iloc[0]
    headline = {
        "data": "simulated returns only, no market data",
        "seed": SEED,
        "level": LEVEL,
        "single_event": {
            "events_per_cell": SINGLE_EVENTS,
            "exact_min": round(float(single["reject_exact"].min()), 4),
            "exact_max": round(float(single["reject_exact"].max()), 4),
            "shortcut_min": round(float(single["reject_shortcut"].min()), 4),
            "shortcut_max": round(float(worst["reject_shortcut"]), 4),
            "shortcut_max_at": {
                "estimation_days": int(worst["estimation_days"]),
                "event_days": int(worst["event_days"]),
            },
            "shortcut_at_120_and_3": round(float(usual["reject_shortcut"]), 4),
            "largest_monte_carlo_se": round(float(single[["se_exact", "se_shortcut"]].max().max()), 4),
        },
        "average_tests": {
            "replications": REPS,
            "events": N_EVENTS,
            "estimation_days": Design().estimation_days,
            "event_days": Design().event_days,
            "rejection": {
                scenario: {
                    row["test"]: round(float(row["reject"]), 4) for _, row in rows.iterrows()
                }
                for scenario, rows in average.groupby("scenario", sort=False)
            },
            "largest_monte_carlo_se": round(float(average["se"].max()), 4),
        },
    }
    (OUTPUT / "headline.json").write_text(json.dumps(headline, indent=2) + "\n")

    print(single.round(4).to_string(index=False))
    print()
    print(average[["scenario", "test", "reject", "se", "mean_car"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
