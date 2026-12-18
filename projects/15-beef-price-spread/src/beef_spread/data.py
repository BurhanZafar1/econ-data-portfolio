"""Load the USDA ERS Choice beef or pork price spread files into one monthly panel.

All values are cents per pound of retail equivalent: every stage is expressed per
pound of meat sold at retail, so the three values can be subtracted from each other.

    retail     retail value
    wholesale  wholesale value (boxed beef, or the pork cutout)
    gross_farm value of the live animal needed for one retail pound
    byproduct  value of the byproducts, which the packer also sells
    net_farm   gross_farm - byproduct, the farm value of the meat alone

The loaders read Choice beef unless ``species="pork"`` is passed.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

COLUMNS = ["retail", "wholesale", "net_farm", "gross_farm", "byproduct"]
HISTORICAL_ITEMS = {
    "Choice beef retail value": "retail",
    "Choice beef wholesale value": "wholesale",
    "Choice beef net farm value": "net_farm",
    "Choice beef gross farm value": "gross_farm",
    "Choice beef byproduct value": "byproduct",
}
CURRENT_ITEMS = {**HISTORICAL_ITEMS, "Choice beef byproduct allowance": "byproduct"}
del CURRENT_ITEMS["Choice beef byproduct value"]
# The data items of each species start with this prefix in both ERS files.
SPECIES_PREFIX = {"beef": "Choice beef", "pork": "Pork"}


def item_names(species: str, current: bool) -> dict[str, str]:
    """Map the ERS data item names of one species to the panel column names.

    The byproduct column is called "byproduct value" in the historical file and
    "byproduct allowance" in the current file.
    """
    if species not in SPECIES_PREFIX:
        raise ValueError(f"unknown species {species!r}; expected one of {sorted(SPECIES_PREFIX)}")
    prefix = SPECIES_PREFIX[species]
    byproduct = "byproduct allowance" if current else "byproduct value"
    return {
        f"{prefix} retail value": "retail",
        f"{prefix} wholesale value": "wholesale",
        f"{prefix} net farm value": "net_farm",
        f"{prefix} gross farm value": "gross_farm",
        f"{prefix} {byproduct}": "byproduct",
    }


# The current file is rounded to 0.1 cent and the historical file is not, so the
# two can differ by 0.05 cent per value, and by 0.1 for a value that is itself a
# difference of two rounded values.
OVERLAP_TOLERANCE = 0.11
IDENTITY_TOLERANCE = 0.11


def _wide(frame: pd.DataFrame, items: dict[str, str], month_column: str) -> pd.DataFrame:
    frame = frame[frame["Data_Item"].isin(items)].copy()
    frame["value"] = pd.to_numeric(frame["Value"].astype(str).str.replace(",", ""), errors="raise")
    frame["month"] = pd.PeriodIndex.from_fields(
        year=frame["Year"].astype(int).to_numpy(), month=frame[month_column].astype(int).to_numpy(), freq="M"
    )
    frame["column"] = frame["Data_Item"].map(items)
    if frame.duplicated(["month", "column"]).any():
        raise ValueError("a month appears twice for the same data item")
    wide = frame.pivot(index="month", columns="column", values="value")
    wide.columns.name = None
    missing = [c for c in COLUMNS if c not in wide.columns]
    if missing:
        raise ValueError(f"the file has no rows for {missing}")
    return wide[COLUMNS].sort_index()


def load_historical(path: Path, species: str = "beef") -> pd.DataFrame:
    """Monthly values of one species from the historical file (1970-01 onward)."""
    return _wide(pd.read_csv(path, encoding="utf-8-sig"), item_names(species, current=False), "Month-number")


def load_current(path: Path, species: str = "beef") -> pd.DataFrame:
    """Monthly values of one species from its current file (last 24 months).

    The file also holds annual and quarterly rows (period numbers 13 to 17) and a
    trailing empty row; only period numbers 1 to 12 are months.
    """
    frame = pd.read_csv(path, encoding="utf-8-sig").dropna(how="all")
    frame = frame[frame["Period_Number"].between(1, 12)]
    return _wide(frame, item_names(species, current=True), "Period_Number")


def overlap_gap(historical: pd.DataFrame, current: pd.DataFrame) -> pd.Series:
    """Largest absolute difference by column over the months both files cover."""
    shared = historical.index.intersection(current.index)
    if len(shared) == 0:
        raise ValueError("the two files share no month, so they cannot be checked against each other")
    return (historical.loc[shared] - current.loc[shared]).abs().max()


def combine(historical: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    """Historical file, extended by the months that only the current file has.

    Stops if the two files disagree where they overlap. The added column ``source``
    records which file each month came from.
    """
    gap = overlap_gap(historical, current)
    if (gap > OVERLAP_TOLERANCE).any():
        raise ValueError(f"the two files disagree in their shared months: {gap.round(3).to_dict()}")
    extra = current.loc[current.index > historical.index.max()]
    panel = pd.concat([historical.assign(source="historical"), extra.assign(source="current")])
    check_panel(panel)
    return panel


def check_panel(panel: pd.DataFrame) -> None:
    """Stop on gaps, missing or non positive values, or a broken accounting identity."""
    expected = pd.period_range(panel.index.min(), panel.index.max(), freq="M")
    if not panel.index.equals(expected):
        raise ValueError("the panel has a missing or repeated month")
    values = panel[COLUMNS]
    if values.isna().any().any():
        raise ValueError("the panel has a missing value")
    if (values <= 0).any().any():
        raise ValueError("the panel has a value that is not positive")
    gap = (values["gross_farm"] - values["byproduct"] - values["net_farm"]).abs().max()
    if gap > IDENTITY_TOLERANCE:
        raise ValueError(f"net farm value is not gross farm value less byproducts (gap {gap:.3f})")
