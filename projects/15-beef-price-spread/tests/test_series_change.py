import numpy as np
import pandas as pd
import pytest

from beef_spread.series_change import (
    change_at_month,
    decimal_places,
    first_month_with_more_decimals,
    fit_ramp,
    largest_monthly_moves,
    log_change_parts,
    ramp,
)


def monthly(values, start="1974-01"):
    return pd.Series(values, index=pd.period_range(start, periods=len(values), freq="M"), dtype=float)


def test_log_change_parts_by_hand():
    # The nominal spread stays at 30 cents while prices double: the real spread halves
    # and the whole fall is the price level.
    nominal = monthly([30.0] * 24, "1977-01")
    real = monthly([60.0] * 12 + [30.0] * 12, "1977-01")
    parts = log_change_parts(nominal, real, 1977, 1978)
    assert parts["log_change_nominal"] == pytest.approx(0.0)
    assert parts["log_change_real"] == pytest.approx(-np.log(2))
    assert parts["log_change_price_level"] == pytest.approx(np.log(2))


def test_log_change_parts_identity_on_random_data():
    rng = np.random.default_rng(3)
    nominal = monthly(rng.uniform(20, 40, 36), "1977-01")
    real = nominal * monthly(np.linspace(3.0, 2.0, 36), "1977-01")
    parts = log_change_parts(nominal, real, 1977, 1979)
    assert parts["log_change_real"] == pytest.approx(parts["log_change_nominal"] - parts["log_change_price_level"])
    assert parts["log_change_price_level"] > 0


def test_log_change_parts_rejects_bad_input():
    nominal = monthly([30.0] * 23, "1977-01")
    with pytest.raises(ValueError, match="1978 has 11 months"):
        log_change_parts(nominal, nominal, 1977, 1978)
    with pytest.raises(ValueError, match="different months"):
        log_change_parts(nominal, monthly([30.0] * 23, "1977-02"), 1977, 1978)
    with pytest.raises(ValueError, match="not positive"):
        log_change_parts(monthly([30.0] * 24, "1977-01"), monthly([-1.0] * 24, "1977-01"), 1977, 1978)


def test_ramp_shape():
    assert ramp(6, 1, 1).tolist() == [0, 0, 1, 1, 1, 1]
    assert ramp(6, 1, 3).tolist() == pytest.approx([0, 0, 1 / 3, 2 / 3, 1, 1])
    with pytest.raises(ValueError):
        ramp(6, 1, 0)


def test_fit_ramp_finds_a_step_without_noise():
    values = np.r_[np.full(40, 50.0), np.full(56, 20.0)]
    best, table = fit_ramp(monthly(values), max_length=36)
    assert best["length"] == 1
    assert best["last_old_month"] == "1977-04"
    assert best["first_new_month"] == "1977-05"
    assert best["size"] == pytest.approx(-30.0)
    assert best["ssr"] == pytest.approx(0.0, abs=1e-6)
    assert len(table) == 36


def test_fit_ramp_finds_a_slow_move_without_noise():
    values = np.r_[np.full(30, 50.0), 50.0 - 30.0 * np.arange(1, 25) / 24, np.full(42, 20.0)]
    best, _ = fit_ramp(monthly(values), max_length=48)
    assert best["length"] == 24
    assert best["last_old_month"] == "1976-06"
    assert best["first_new_month"] == "1978-06"
    assert best["size"] == pytest.approx(-30.0)
    assert best["ssr_step_ratio"] > 100


def test_fit_ramp_tells_step_from_slow_move_with_noise_and_seasons():
    rng = np.random.default_rng(11)
    n = 156
    index = pd.period_range("1974-01", periods=n, freq="M")
    season = 3.0 * np.cos(2 * np.pi * (index.month - 1) / 12)
    noise = rng.normal(0, 2.0, n)
    step = pd.Series(50.0 - 20.0 * ramp(n, 59, 1) + season + noise, index=index)
    slow = pd.Series(50.0 - 20.0 * ramp(n, 36, 60) + season + noise, index=index)
    best_step, _ = fit_ramp(step, max_length=96)
    best_slow, _ = fit_ramp(slow, max_length=96)
    assert best_step["length"] <= 3
    assert abs(best_step["size"] + 20.0) < 2.0
    assert 40 <= best_slow["length"] <= 80
    assert abs(best_slow["size"] + 20.0) < 2.0
    assert best_slow["ssr_step_ratio"] > 1.5


def test_fit_ramp_matches_the_full_regression():
    # The size from the partialled out fit equals the coefficient of a regression
    # on the month of year dummies and the ramp together.
    rng = np.random.default_rng(5)
    n = 72
    index = pd.period_range("1974-01", periods=n, freq="M")
    series = pd.Series(rng.normal(0, 1, n).cumsum() + 10, index=index)
    best, table = fit_ramp(series, max_length=12)
    row = table.loc[table["length"] == best["length"]].iloc[0]
    last_old = list(index.astype(str)).index(row["last_old_month"])
    dummies = np.column_stack([np.ones(n)] + [(index.month == m).astype(float) for m in range(2, 13)])
    design = np.column_stack([dummies, ramp(n, last_old, best["length"])])
    coefficients, *_ = np.linalg.lstsq(design, series.to_numpy(), rcond=None)
    residual = series.to_numpy() - design @ coefficients
    assert best["size"] == pytest.approx(coefficients[-1])
    assert best["ssr"] == pytest.approx(float(residual @ residual))


def test_fit_ramp_rejects_bad_input():
    with pytest.raises(ValueError, match="too short"):
        fit_ramp(monthly([1.0] * 20), max_length=3)
    gappy = monthly([1.0] * 40).drop(pd.Period("1975-03", freq="M"))
    with pytest.raises(ValueError, match="one row per calendar month"):
        fit_ramp(gappy, max_length=3)
    missing = monthly([1.0] * 40)
    missing.iloc[5] = np.nan
    with pytest.raises(ValueError, match="missing months"):
        fit_ramp(missing, max_length=3)


def test_largest_monthly_moves():
    moves = largest_monthly_moves(monthly([10, 11, 10, 20, 19, 20, 19]), top=2)
    assert moves["month"].tolist()[0] == "1974-04"
    assert moves["change"].tolist()[0] == pytest.approx(10.0)
    assert moves["in_sd"].iloc[0] > 2


def test_decimal_places():
    places = decimal_places(pd.Series(["33.7", "25.0288", "120", "-4.50", " 7.1 "]))
    assert places.tolist() == [1, 4, 0, 2, 1]
    with pytest.raises(ValueError, match="plain decimal"):
        decimal_places(pd.Series(["1.2", "n.a."]))


def test_first_month_with_more_decimals():
    months = pd.period_range("1978-10", periods=5, freq="M")
    places = pd.Series([1, 1, 1, 4, 1])
    assert first_month_with_more_decimals(months, places) == pd.Period("1979-01", freq="M")
    assert first_month_with_more_decimals(months, pd.Series([1, 0, 1, 1, 1])) is None
    # The order of the rows does not matter.
    assert first_month_with_more_decimals(months[::-1], places[::-1]) == pd.Period("1979-01", freq="M")


def test_change_at_month_by_hand():
    index = pd.period_range("1976-01", periods=36, freq="M")
    # Alternating changes of plus and minus one percent, with one jump of twenty percent.
    logs = np.cumsum(np.r_[0.0, np.tile([0.01, -0.01], 18)[:35]])
    logs[20:] += 0.20
    panel = pd.DataFrame({"a": np.exp(logs), "b": np.exp(np.cumsum(np.r_[0.0, np.tile([0.01, -0.01], 18)[:35]]))}, index=index)
    table = change_at_month(panel, "1977-09", "1976-02", "1978-12").set_index("series")
    # The twentieth change is minus one percent, and the jump of twenty is added to it.
    assert table.loc["a", "log_change"] == pytest.approx(0.19)
    assert table.loc["a", "rank"] == 1
    assert table.loc["a", "in_sd"] > 4
    assert table.loc["b", "log_change"] == pytest.approx(-0.01)
    assert table.loc["b", "reference_months"] == 35


def test_change_at_month_rejects_bad_input():
    index = pd.period_range("1976-01", periods=36, freq="M")
    panel = pd.DataFrame({"a": np.linspace(1, 2, 36)}, index=index)
    with pytest.raises(ValueError, match="no one month change"):
        change_at_month(panel, "1976-01", "1976-02", "1978-12")
    with pytest.raises(ValueError, match="fewer than 24"):
        change_at_month(panel, "1977-01", "1976-02", "1976-12")
    with pytest.raises(ValueError, match="positive"):
        change_at_month(panel - 1.5, "1977-01", "1976-02", "1978-12")
