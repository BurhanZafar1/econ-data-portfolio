"""Extract the three soybean complex series from the World Bank Pink Sheet.

    curl -L -o CMO-Historical-Data-Monthly.xlsx "<WORKBOOK_URL below>"
    python get_pink_sheet.py CMO-Historical-Data-Monthly.xlsx

The workbook is downloaded by hand (browser or curl) because the World Bank file
server answered HTTP 403 to Python's urllib on 2026-12-09, while curl worked.
The script reads the local workbook and writes
data/raw/pink_sheet_soy_complex.csv (monthly, from 1992-01) and
data/raw/pink_sheet_source.json (URL, retrieval date, the workbook's own
"Updated on" line and its SHA-256). The workbook itself (about 0.6 MB) is not
committed.

The committed extract was made on 2026-12-09 from the workbook dated
"Updated on December 02, 2026".

Source page: https://www.worldbank.org/en/research/commodity-markets
The link to "Monthly prices" on that page changes once a year. If WORKBOOK_URL
stops working, copy the new link from the source page.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from crush_margin.crosscheck import PINK_SHEET_COLUMNS, parse_pink_sheet_rows  # noqa: E402

RAW = ROOT / "data" / "raw"
SOURCE_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WORKBOOK_URL = (
    "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/"
    "related/CMO-Historical-Data-Monthly.xlsx"
)
SHEET = "Monthly Prices"
FIRST_MONTH = "1992-01"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python get_pink_sheet.py path/to/CMO-Historical-Data-Monthly.xlsx")
    path = Path(sys.argv[1])
    blob = path.read_bytes()
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(workbook[SHEET].iter_rows(values_only=True))
    prices = parse_pink_sheet_rows(rows).loc[FIRST_MONTH:]
    updated = next((str(r[0]) for r in rows[:6] if r[0] and str(r[0]).startswith("Updated")), "")

    RAW.mkdir(parents=True, exist_ok=True)
    prices.to_csv(RAW / "pink_sheet_soy_complex.csv", date_format="%Y-%m-%d")
    source = {
        "source_page": SOURCE_PAGE,
        "workbook_url": WORKBOOK_URL,
        "sheet": SHEET,
        "columns": PINK_SHEET_COLUMNS,
        "units": "nominal US dollars per metric ton, monthly average",
        "workbook_updated_line": updated,
        "retrieved": date.today().isoformat(),
        "workbook_sha256": hashlib.sha256(blob).hexdigest(),
    }
    (RAW / "pink_sheet_source.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    print(f"{len(prices)} months, {prices.index.min():%Y-%m} to {prices.index.max():%Y-%m}; {updated}")


if __name__ == "__main__":
    main()
