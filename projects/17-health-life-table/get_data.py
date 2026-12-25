"""Download WHO life tables for a few countries into data/raw/.

    python get_data.py

Source: World Health Organization, Global Health Observatory (GHO), life tables by
country. https://www.who.int/data/gho/data/indicators/indicator-details/GHO/gho-ghe-life-tables

The GHO OData API (https://ghoapi.azureedge.net/api/) publishes each column of the
abridged life table as its own indicator:

    LIFE_0000000029  nMx  age specific death rate between ages x and x+n
    LIFE_0000000030  nqx  probability of dying between ages x and x+n
    LIFE_0000000031  lx   number of people left alive at age x
    LIFE_0000000032  ndx  number of people dying between ages x and x+n
    LIFE_0000000033  nLx  person years lived between ages x and x+n
    LIFE_0000000034  Tx   person years lived above age x
    LIFE_0000000035  ex   expectation of life at age x

This script keeps the United States, Pakistan and Japan in 2000 and 2019, for males,
females and both sexes: 18 tables of 19 age groups. The values are kept exactly as
the API returns them (the unrounded NumericValue field) in one tidy file,
data/raw/who_gho_life_tables.csv. The URLs, the retrieval date and the SHA-256 of
that file are written to data/raw/source.json.

A second file, data/raw/who_gho_infant_all_countries.csv, holds four numbers from
the both sexes table of every country in the same two years: survivors at ages 0 and
1 and the deaths and person years lived in the first year of life. They are enough
to work out the ax that WHO used for infants in each country.

The committed files were downloaded on 2026-12-24. WHO revises these estimates, so
running this script later can change the numbers in the README.
"""

from __future__ import annotations

import hashlib
import json
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
API = "https://ghoapi.azureedge.net/api/"
SOURCE_PAGE = (
    "https://www.who.int/data/gho/data/indicators/indicator-details/GHO/gho-ghe-life-tables"
)
INDICATORS = {
    "LIFE_0000000029": "mx",
    "LIFE_0000000030": "qx",
    "LIFE_0000000031": "lx",
    "LIFE_0000000032": "dx",
    "LIFE_0000000033": "Lx",
    "LIFE_0000000034": "Tx",
    "LIFE_0000000035": "ex",
}
COUNTRIES = ["USA", "PAK", "JPN"]
YEARS = [2000, 2019]
SEXES = {"SEX_MLE": "male", "SEX_FMLE": "female", "SEX_BTSX": "both"}


def url_for(indicator: str) -> str:
    countries = " or ".join(f"SpatialDim eq '{c}'" for c in COUNTRIES)
    years = " or ".join(f"TimeDim eq {y}" for y in YEARS)
    query = urllib.parse.quote(f"({countries}) and ({years})")
    return f"{API}{indicator}?$filter={query}"


def fetch(url: str) -> list[dict]:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read())["value"]


def infant_url(indicator: str) -> str:
    years = " or ".join(f"TimeDim eq {y}" for y in YEARS)
    ages = "Dim2 eq 'AGEGROUP_YEARS00-01' or Dim2 eq 'AGEGROUP_YEARS01-04'"
    query = urllib.parse.quote(
        f"SpatialDimType eq 'COUNTRY' and Dim1 eq 'SEX_BTSX' and ({ages}) and ({years})"
    )
    return f"{API}{indicator}?$filter={query}"


def infant_file() -> tuple[pd.DataFrame, dict]:
    codes = {v: k for k, v in INDICATORS.items()}
    urls, parts = {}, {}
    for column in ["lx", "dx", "Lx"]:
        urls[column] = infant_url(codes[column])
        rows = pd.DataFrame(fetch(urls[column]))
        rows["age"] = rows["Dim2"].map(age_start)
        parts[column] = rows.set_index(["SpatialDim", "TimeDim", "age"])["NumericValue"]
    out = pd.DataFrame({
        "l0": parts["lx"].xs(0, level="age"),
        "l1": parts["lx"].xs(1, level="age"),
        "d0": parts["dx"].xs(0, level="age"),
        "L0": parts["Lx"].xs(0, level="age"),
    }).reset_index().rename(columns={"SpatialDim": "country", "TimeDim": "year"})
    if out.isna().any().any() or out.duplicated(["country", "year"]).any():
        raise SystemExit("the all country infant file is incomplete")
    return out.sort_values(["country", "year"]), urls


def age_start(code: str) -> int:
    """'AGEGROUP_YEARS05-09' gives 5 and 'AGEGROUP_YEARS85PLUS' gives 85."""
    return int(code.removeprefix("AGEGROUP_YEARS")[:2])


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    frames, urls, who_dates = [], {}, set()
    for indicator, column in INDICATORS.items():
        urls[column] = url_for(indicator)
        rows = pd.DataFrame(fetch(urls[column]))
        who_dates.update(rows["Date"].str[:10])
        frames.append(pd.DataFrame({
            "country": rows["SpatialDim"],
            "year": rows["TimeDim"],
            "sex": rows["Dim1"].map(SEXES),
            "age": rows["Dim2"].map(age_start),
            "column": column,
            "value": rows["NumericValue"],
        }))
    long = pd.concat(frames, ignore_index=True)
    wide = (
        long.pivot(index=["country", "year", "sex", "age"], columns="column", values="value")
        .reset_index()[["country", "year", "sex", "age", *INDICATORS.values()]]
        .sort_values(["country", "year", "sex", "age"])
    )
    expected = len(COUNTRIES) * len(YEARS) * len(SEXES) * 19
    if len(wide) != expected or wide.isna().any().any():
        raise SystemExit(f"expected {expected} complete rows, got {len(wide)}")
    path = RAW / "who_gho_life_tables.csv"
    wide.to_csv(path, index=False, float_format="%.12g")
    infants, infant_urls = infant_file()
    infant_path = RAW / "who_gho_infant_all_countries.csv"
    infants.to_csv(infant_path, index=False, float_format="%.12g")
    source = {
        "source": "World Health Organization, Global Health Observatory, life tables by country",
        "source_page": SOURCE_PAGE,
        "api_urls": urls,
        "retrieved": date.today().isoformat(),
        "who_record_dates": sorted(who_dates),
        "rows": len(wide),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "infant_file_api_urls": infant_urls,
        "infant_file_rows": len(infants),
        "infant_file_sha256": hashlib.sha256(infant_path.read_bytes()).hexdigest(),
    }
    (RAW / "source.json").write_text(json.dumps(source, indent=2) + "\n")
    print(f"wrote {path.relative_to(ROOT)}: {len(wide)} rows")
    print(f"wrote {infant_path.relative_to(ROOT)}: {len(infants)} rows")


if __name__ == "__main__":
    main()
