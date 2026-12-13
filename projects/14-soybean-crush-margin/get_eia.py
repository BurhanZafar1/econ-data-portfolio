"""Download US biodiesel and renewable diesel production from the EIA.

    python get_eia.py

Source: US Energy Information Administration, Monthly Energy Review,
Table 10.4a (biodiesel overview) and Table 10.4b (renewable diesel fuel
overview). No API key is needed for these CSV files.

    https://www.eia.gov/totalenergy/data/monthly/
    https://www.eia.gov/totalenergy/data/browser/csv.php?tbl=T10.04A
    https://www.eia.gov/totalenergy/data/browser/csv.php?tbl=T10.04B

The script keeps the rows of two series, production in million gallons
(BDPRMUS and B1PRMUS), exactly as published, including the annual totals the
EIA stores as month 13. It writes data/raw/eia_biomass_diesel.csv and
data/raw/eia_source.json (URLs, retrieval date and the SHA-256 of each
downloaded table). The full tables (about 0.5 MB together) are not committed.

The committed extract was downloaded on 2026-12-12 and ends in 2026-08. The
EIA revises recent months, so a later download can differ from the README.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from crush_margin.biofuel import EXTRACT, MER_SERIES, parse_mer  # noqa: E402

RAW = ROOT / "data" / "raw"
SOURCE_PAGE = "https://www.eia.gov/totalenergy/data/monthly/"
URL = "https://www.eia.gov/totalenergy/data/browser/csv.php?tbl={table}"
TABLES = {"BDPRMUS": "T10.04A", "B1PRMUS": "T10.04B"}
COLUMNS = ["MSN", "YYYYMM", "Value", "Description", "Unit"]


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    kept, source = [], {}
    for msn, table in TABLES.items():
        url = URL.format(table=table)
        with urllib.request.urlopen(url, timeout=120) as response:
            raw = response.read()
        frame = pd.read_csv(io.BytesIO(raw), dtype=str)
        missing = [c for c in COLUMNS if c not in frame.columns]
        if missing:
            raise RuntimeError(f"unexpected response for {table}: no column {missing}")
        rows = frame.loc[frame["MSN"] == msn, COLUMNS]
        series = parse_mer(rows, msn)  # stops here if the layout or the unit changed
        kept.append(rows)
        source[msn] = {
            "table": table,
            "url": url,
            "name": MER_SERIES[msn],
            "description": rows["Description"].iloc[0],
            "unit": rows["Unit"].iloc[0],
            "first_month": f"{series.index.min():%Y-%m}",
            "last_month": f"{series.index.max():%Y-%m}",
            "table_sha256": hashlib.sha256(raw).hexdigest(),
        }
        print(f"{msn:<8} {len(series):>4} months, {series.index.min():%Y-%m} to {series.index.max():%Y-%m}")
    pd.concat(kept, ignore_index=True).to_csv(RAW / EXTRACT, index=False)
    meta = {
        "source": "US Energy Information Administration, Monthly Energy Review, Tables 10.4a and 10.4b",
        "source_page": SOURCE_PAGE,
        "retrieved": date.today().isoformat(),
        "series": source,
    }
    (RAW / "eia_source.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
