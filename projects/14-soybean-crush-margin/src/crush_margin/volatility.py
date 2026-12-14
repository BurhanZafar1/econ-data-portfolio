"""Price volatility of soybeans, corn and wheat by decade.

Volatility here is the standard deviation of the monthly log change in price,
multiplied by the square root of 12 so that it reads as percent a year.

The IMF benchmark prices are averages over the month, not prices on the last
day. Averaging smooths the series: for a price that follows a random walk day
by day, the change between two monthly averages has about two thirds of the
variance of the change between two month end prices, and a first order
autocorrelation of about 0.25 (Working, 1960, "Note on the correlation of first
differences of averages in a random chain", Econometrica 28). The numbers from
this module are therefore lower than volatility measured on daily or month end
prices, and `first_autocorrelation` is reported so a reader can see the effect.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from .data import check_panel

# FRED series id -> column name. Monthly averages in nominal US dollars per
# metric ton (IMF Primary Commodity Prices).
CROP_SERIES = {
    "PSOYBUSDM": "soybeans",
    "PMAIZMTUSDM": "corn",
    "PWHEAMTUSDM": "wheat",
}
GRAIN_SERIES = ("PMAIZMTUSDM", "PWHEAMTUSDM")  # the two not already used by the margin
MONTHS_PER_YEAR = 12
DEFAULT_BLOCK = 6
DEFAULT_DRAWS = 2000


def load_crops(raw_dir: Path) -> pd.DataFrame:
    """Return a monthly panel with columns soybeans, corn and wheat (USD per metric ton)."""
    columns = []
    for series, name in CROP_SERIES.items():
        frame = pd.read_csv(raw_dir / f"{series}.csv", parse_dates=["observation_date"])
        columns.append(frame.set_index("observation_date")[series].rename(name))
    prices = pd.concat(columns, axis=1).sort_index()
    prices.index.name = "month"
    check_panel(prices)
    return prices


def log_returns(prices: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    """Monthly log change in percent. The first month has no change and is dropped."""
    if (np.asarray(prices, dtype=float) <= 0).any():
        raise ValueError("prices must be positive")
    return (100 * np.log(prices).diff()).iloc[1:]


def annualized_volatility(returns: pd.Series | np.ndarray) -> float:
    """Sample standard deviation of monthly changes times the square root of 12."""
    values = np.asarray(returns, dtype=float)
    if len(values) < 2:
        raise ValueError("need at least two changes")
    return float(values.std(ddof=1) * np.sqrt(MONTHS_PER_YEAR))


def first_autocorrelation(returns: pd.Series | np.ndarray) -> float:
    """Correlation of the series with itself one month earlier."""
    values = np.asarray(returns, dtype=float)
    if len(values) < 3:
        raise ValueError("need at least three changes")
    return float(np.corrcoef(values[1:], values[:-1])[0, 1])


def decade_label(month: pd.Timestamp) -> str:
    """"1990s" for any month from 1990-01 to 1999-12, and so on."""
    return f"{month.year // 10 * 10}s"


def _block_resample(values: np.ndarray, block: int, draws: int, rng: np.random.Generator) -> np.ndarray:
    """`draws` circular block resamples of `values`, one per row, each as long as the data."""
    n = len(values)
    if block < 1 or block > n:
        raise ValueError("block length must be between 1 and the number of changes")
    blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(draws, blocks))
    positions = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return values[positions.reshape(draws, -1)[:, :n]]


def block_bootstrap_interval(
    returns: pd.Series | np.ndarray,
    block: int = DEFAULT_BLOCK,
    draws: int = DEFAULT_DRAWS,
    level: float = 0.95,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile interval for the annualized volatility from a circular block bootstrap.

    Blocks of `block` consecutive months are drawn with replacement, wrapping
    from the last month to the first, and joined until the resample is as long
    as the data. Drawing blocks keeps the month to month dependence that
    averaged prices have, which drawing single months would destroy.
    """
    values = np.asarray(returns, dtype=float)
    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")
    resamples = _block_resample(values, block, draws, np.random.default_rng(seed))
    vols = resamples.std(axis=1, ddof=1) * np.sqrt(MONTHS_PER_YEAR)
    tail = (1 - level) / 2
    low, high = np.quantile(vols, [tail, 1 - tail])
    return float(low), float(high)


def volatility_by_decade(
    prices: pd.DataFrame,
    block: int = DEFAULT_BLOCK,
    draws: int = DEFAULT_DRAWS,
    seed: int = 0,
) -> pd.DataFrame:
    """One row per crop and decade: months, volatility, interval and autocorrelation.

    A change is assigned to the decade of the month it ends in, so the change
    from 1999-12 to 2000-01 belongs to the 2000s. The first and last decades in
    the data can be incomplete; the months column shows how many changes each
    row rests on.
    """
    returns = log_returns(prices)
    labels = pd.Series([decade_label(m) for m in returns.index], index=returns.index)
    rows = []
    for crop in returns.columns:
        for decade, part in returns[crop].groupby(labels):
            low, high = block_bootstrap_interval(part, block=block, draws=draws, seed=seed)
            rows.append(
                {
                    "crop": crop,
                    "decade": decade,
                    "first_month": f"{part.index.min():%Y-%m}",
                    "last_month": f"{part.index.max():%Y-%m}",
                    "months": int(len(part)),
                    "volatility_pct_per_year": annualized_volatility(part),
                    "interval_low": low,
                    "interval_high": high,
                    "largest_monthly_fall_pct": float(part.min()),
                    "largest_monthly_rise_pct": float(part.max()),
                    "first_autocorrelation": first_autocorrelation(part),
                }
            )
    return pd.DataFrame(rows)


def equal_variance_test(returns: pd.Series, labels: pd.Series) -> dict[str, float]:
    """Brown-Forsythe test that the groups of `returns` given by `labels` share one variance.

    The test compares absolute deviations from each group's median, which makes
    it less sensitive to fat tails than a test on squared deviations. It
    assumes independent observations. Changes in monthly averages are
    positively autocorrelated, so the p value is somewhat too small and should
    be read as a guide.
    """
    groups = [part.to_numpy(dtype=float) for _, part in returns.groupby(labels)]
    if len(groups) < 2:
        raise ValueError("need at least two groups")
    statistic, p_value = stats.levene(*groups, center="median")
    return {"statistic": float(statistic), "p_value": float(p_value), "groups": len(groups)}


def volatility_ratio_interval(
    numerator: pd.Series | np.ndarray,
    denominator: pd.Series | np.ndarray,
    block: int = DEFAULT_BLOCK,
    draws: int = DEFAULT_DRAWS,
    level: float = 0.95,
    seed: int = 0,
) -> dict[str, float]:
    """Ratio of two volatilities with a block bootstrap interval.

    The two samples are resampled separately, which is right for two periods
    that do not overlap. A ratio whose interval excludes 1 is evidence that
    volatility differs between the two periods.
    """
    a = np.asarray(numerator, dtype=float)
    b = np.asarray(denominator, dtype=float)
    rng = np.random.default_rng(seed)

    sd_a = _block_resample(a, block, draws, rng).std(axis=1, ddof=1)
    sd_b = _block_resample(b, block, draws, rng).std(axis=1, ddof=1)
    ratios = sd_a / sd_b
    tail = (1 - level) / 2
    low, high = np.quantile(ratios, [tail, 1 - tail])
    return {
        "ratio": float(a.std(ddof=1) / b.std(ddof=1)),
        "interval_low": float(low),
        "interval_high": float(high),
    }
