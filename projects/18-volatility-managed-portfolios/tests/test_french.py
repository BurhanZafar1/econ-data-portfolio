import numpy as np
import pandas as pd
import pytest

from volman.french import parse_french_csv

MONTHLY = """This file was created using the 202610 CRSP database.
Some description.

,Mkt-RF,SMB,HML,RF
192607,   2.89,  -2.42,  -2.75,   0.22
192608,   2.64,  -1.44,   4.13,   0.25
192609,   0.38, -99.99,   0.05,   0.23

 Annual Factors: January-December
,Mkt-RF,SMB,HML,RF
  1927,  29.47,  -2.04,  -4.54,   3.12

Copyright 2026 Eugene F. Fama and Kenneth R. French
"""

DAILY = """This file was created by using the 202610 CRSP database.

,Mom
19261103,   0.56
19261104,  -0.50

Copyright 2026 Eugene F. Fama and Kenneth R. French
"""


def test_monthly_block_only_and_month_end_dates():
    frame = parse_french_csv(MONTHLY, "monthly")
    assert list(frame.columns) == ["Mkt-RF", "SMB", "HML", "RF"]
    assert list(frame.index) == list(pd.to_datetime(["1926-07-31", "1926-08-31", "1926-09-30"]))
    assert frame.loc["1926-08-31", "HML"] == pytest.approx(4.13)
    # the annual row for 1927 is not read as a month
    assert len(frame) == 3


def test_missing_code_becomes_nan():
    frame = parse_french_csv(MONTHLY, "monthly")
    assert np.isnan(frame.loc["1926-09-30", "SMB"])
    assert frame.loc["1926-09-30", "Mkt-RF"] == pytest.approx(0.38)


def test_daily_rows():
    frame = parse_french_csv(DAILY, "daily")
    assert list(frame.index) == list(pd.to_datetime(["1926-11-03", "1926-11-04"]))
    assert frame["Mom"].tolist() == pytest.approx([0.56, -0.50])


def test_wrong_frequency_raises():
    with pytest.raises(ValueError):
        parse_french_csv(DAILY, "monthly")
