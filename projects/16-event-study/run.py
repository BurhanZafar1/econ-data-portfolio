"""Size and power of three event study tests on simulated events.

Every return here is drawn from a random number generator with a fixed seed. Nothing
is market data. Run from this folder: python run.py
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

from event_study.simulate import rejection_rates

OUT = ROOT / "output"
REPS = 2000
N_EVENTS = 50
LEVEL = 0.05
SEED = 20261222

SCENARIOS = [
    ("No effect, variance unchanged", dict(effect=0.0, variance_ratio=1.0)),
    ("No effect, variance doubles", dict(effect=0.0, variance_ratio=2.0)),
    ("1 percent effect, variance unchanged", dict(effect=0.01, variance_ratio=1.0)),
    ("1 percent effect, variance doubles", dict(effect=0.01, variance_ratio=2.0)),
]
LABELS = {"cross_sectional_t": "Cross sectional t", "patell_z": "Patell", "bmp_t": "BMP"}


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    for i, (name, kwargs) in enumerate(SCENARIOS):
        rates = rejection_rates(seed=SEED + i, reps=REPS, level=LEVEL, n_events=N_EVENTS, **kwargs)
        for test, rate in rates.items():
            rows.append({
                "scenario": name,
                "effect": kwargs["effect"],
                "variance_ratio": kwargs["variance_ratio"],
                "test": LABELS[test],
                "rejection_rate": rate,
                "monte_carlo_se": float(np.sqrt(rate * (1 - rate) / REPS)),
            })
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "rejection_rates.csv", index=False, float_format="%.4f")

    wide = table.pivot(index="scenario", columns="test", values="rejection_rate")
    wide = wide.loc[[s for s, _ in SCENARIOS], list(LABELS.values())]
    print(f"Share of {REPS} simulated studies of {N_EVENTS} events that reject at {LEVEL:.0%}, two sided")
    print((100 * wide).round(1).to_string())

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    width = 0.26
    x = np.arange(len(wide))
    for j, test in enumerate(wide.columns):
        ax.bar(x + (j - 1) * width, 100 * wide[test], width, label=test)
    ax.axhline(100 * LEVEL, color="black", linewidth=0.8, linestyle="--")
    ax.text(len(wide) - 0.55, 100 * LEVEL + 1.5, "5 percent", fontsize=8, ha="right")
    ax.set_xticks(x)
    ax.set_xticklabels([s.replace(", ", ",\n") for s in wide.index], fontsize=8)
    ax.set_ylabel("Studies that reject at 5 percent (percent)")
    ax.set_title(f"Simulated data: {REPS} studies of {N_EVENTS} events, three day window", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig1_rejection_rates.png", dpi=150)


if __name__ == "__main__":
    main()
