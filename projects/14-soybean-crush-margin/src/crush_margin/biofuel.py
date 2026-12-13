"""US biomass based diesel production (EIA) set against the soybean oil share.

Biomass based diesel here means biodiesel plus renewable diesel fuel, the two
fuels that use vegetable oils and fats as feedstock. The sum is made in this
module; the EIA publishes the two series in separate tables of its Monthly
Energy Review.

The functions that compare two series are written to show how little a
correlation between two trending series proves: the same pair is compared in
levels, after removing a straight line from each, and in changes over 12 months.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

EXTRACT = "eia_biomass_diesel.csv"
# Monthly Energy Review series codes -> column name. Both are production in million gallons.
MER_SERIES = {
    "BDPRMUS": "biodiesel",
    "B1PRMUS": "renewable_diesel",
}
MER_UNIT = "Million Gallons"
ANNUAL_ROW = 13  # the Monthly Energy Review marks the annual total of a year as month 13


def parse_mer(frame: pd.DataFrame, msn: str) -> pd.Series:
    """Return one monthly series from a Monthly Energy Review CSV table.

    The table is in long form with columns MSN, YYYYMM, Value and Unit. Rows
    with month 13 are annual totals and are dropped. Raises ValueError if the
    series is absent, is not in million gallons, has a value that is not a
    number (the EIA writes "Not Available"), is negative, or skips a month.
    """
    rows = frame[frame["MSN"] == msn]
    if rows.empty:
        raise ValueError(f"series {msn} is not in the table")
    units = set(rows["Unit"])
    if units != {MER_UNIT}:
        raise ValueError(f"series {msn} has unit {sorted(units)}, expected {MER_UNIT}")
    yyyymm = rows["YYYYMM"].astype(int)
    rows = rows[yyyymm % 100 != ANNUAL_ROW]
    values = pd.to_numeric(rows["Value"], errors="coerce")
    if values.isna().any():
        bad = rows.loc[values.isna(), "YYYYMM"].iloc[0]
        raise ValueError(f"series {msn} has a value that is not a number in {bad}")
    if (values < 0).any():
        raise ValueError(f"series {msn} has a negative value")
    index = pd.to_datetime(rows["YYYYMM"].astype(int).astype(str), format="%Y%m")
    series = pd.Series(values.to_numpy(dtype=float), index=index, name=MER_SERIES.get(msn, msn)).sort_index()
    series.index.name = "month"
    expected = pd.date_range(series.index.min(), series.index.max(), freq="MS")
    if not series.index.equals(expected):
        raise ValueError(f"series {msn} is not one row per calendar month")
    return series


def load_biomass_diesel(raw_dir: Path) -> pd.DataFrame:
    """Monthly production in million gallons: biodiesel, renewable_diesel and their sum.

    Only months in which both fuels are reported are kept, so the sum never
    treats an unreported fuel as zero.
    """
    frame = pd.read_csv(raw_dir / EXTRACT)
    parts = [parse_mer(frame, msn) for msn in MER_SERIES]
    out = pd.concat(parts, axis=1).dropna()
    out["biomass_diesel"] = out["biodiesel"] + out["renewable_diesel"]
    return out


def per_day(monthly_total: pd.Series) -> pd.Series:
    """Divide a monthly total by the number of days in its month.

    A 28 day February produces less than a 31 day March at the same daily rate,
    so monthly totals are compared per day.
    """
    return monthly_total / monthly_total.index.days_in_month


def detrend(series: pd.Series) -> pd.Series:
    """Residual of a least squares straight line through the series against time."""
    t = np.arange(len(series), dtype=float)
    slope, intercept = np.polyfit(t, series.to_numpy(dtype=float), 1)
    return series - (intercept + slope * t)


def trend_correlation(series: pd.Series) -> float:
    """Correlation of the series with the calendar (0, 1, 2, ... by month)."""
    return float(np.corrcoef(np.arange(len(series), dtype=float), series.to_numpy(dtype=float))[0, 1])


def changes(share: pd.Series, production: pd.Series, months: int = 12) -> pd.DataFrame:
    """Change in the share (percentage points) and log change in production (percent) over `months` months."""
    out = pd.DataFrame(
        {
            "share_change_pp": share.diff(months),
            "production_change_pct": 100 * np.log(production).diff(months),
        }
    )
    return out.dropna()


def compare(share: pd.Series, production: pd.Series, months: int = 12) -> dict[str, float]:
    """Correlation of two monthly series in levels, detrended and in changes.

    share is in percent and its change is in percentage points. production must
    be positive and its change is the log change in percent. Changes are taken
    over `months` months, which also removes a fixed seasonal pattern when
    months is 12. The two series must share one index with no missing value.
    """
    if not share.index.equals(production.index):
        raise ValueError("the two series do not share one index")
    if share.isna().any() or production.isna().any():
        raise ValueError("missing value in a series")
    if (production <= 0).any():
        raise ValueError("production must be positive")
    if len(share) <= months + 2:
        raise ValueError("too few months for the requested change")
    d = changes(share, production, months)
    d_share, d_prod = d["share_change_pp"], d["production_change_pct"]
    return {
        "months": int(len(share)),
        "level_correlation": float(share.corr(production)),
        "share_correlation_with_calendar": trend_correlation(share),
        "production_correlation_with_calendar": trend_correlation(production),
        "detrended_correlation": float(detrend(share).corr(detrend(production))),
        "change_months": int(len(d_share)),
        "change_correlation": float(d_share.corr(d_prod)),
    }


def change_regression(share: pd.Series, production: pd.Series, months: int = 12) -> dict[str, float]:
    """Regress the change in the share on the log change in production.

    The slope is in percentage points of share per one percent of production.
    Changes over `months` months overlap, so the errors are correlated by
    construction; the standard error is Newey-West with `months` lags.
    """
    d = changes(share, production, months)
    d_share, d_prod = d["share_change_pp"], d["production_change_pct"]
    fit = sm.OLS(d_share.to_numpy(dtype=float), sm.add_constant(d_prod.to_numpy(dtype=float))).fit(
        cov_type="HAC", cov_kwds={"maxlags": months}
    )
    return {
        "slope": float(fit.params[1]),
        "se": float(fit.bse[1]),
        "p_value": float(fit.pvalues[1]),
        "r_squared": float(fit.rsquared),
        "n": int(fit.nobs),
    }


def lead_lag(share: pd.Series, production: pd.Series, shifts: list[int], months: int = 12) -> dict[int, float]:
    """Correlation of the change in the share with the change in production `shift` months earlier.

    A positive shift pairs the share with earlier production; a negative shift
    pairs it with later production.
    """
    d_share = share.diff(months)
    d_prod = 100 * np.log(production).diff(months)
    return {int(k): float(d_share.corr(d_prod.shift(k))) for k in shifts}
