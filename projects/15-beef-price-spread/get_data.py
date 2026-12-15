"""Download the USDA ERS Meat Price Spreads files used by this project into data/raw/.

    python get_data.py

Source page: https://www.ers.usda.gov/data-products/meat-price-spreads

Two files are used:

* the historical monthly file for beef, pork and broilers (monthly from 1970-01),
  of which only the Choice beef rows are kept, exactly as published;
* the current Choice beef file (the last 24 months), kept whole. It supplies the
  months that the historical file does not have yet.

The committed files were downloaded on 2026-12-14 (ERS page: updated 12/10/2026).
Running this script replaces them with the latest release, so later numbers can
differ from the README. The URLs carry a media number that ERS may change when it
reorganizes its site; if a download fails, take the links from the source page.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
SOURCE_PAGE = "https://www.ers.usda.gov/data-products/meat-price-spreads"
HISTORICAL_URL = (
    "https://www.ers.usda.gov/media/5028/historical-monthly-price-spread-data-for-beef-pork-broilers.csv"
)
CURRENT_URL = (
    "https://www.ers.usda.gov/media/5020/choice-beef-values-and-spreads-and-the-all-fresh-retail-value.csv"
)
HISTORICAL_HEADER = "Year,Month,Month-number,Data_Item,Value,Units"
CURRENT_HEADER = "Year,Period,Period_Number,Data_Item,Value,Units"


def fetch(url: str) -> bytes:
    """Download one file. ERS refuses requests that carry no browser style user agent."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def beef_rows(text: str) -> str:
    """Keep the header and the Choice beef rows of the historical file, unchanged."""
    lines = text.splitlines()
    if lines[0] != HISTORICAL_HEADER:
        raise RuntimeError(f"unexpected header in the historical file: {lines[0][:80]!r}")
    kept = [lines[0]] + [line for line in lines[1:] if ",Choice beef " in line]
    return "\n".join(kept) + "\n"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    historical = fetch(HISTORICAL_URL)
    current = fetch(CURRENT_URL)

    historical_text = beef_rows(historical.decode("utf-8-sig"))
    current_text = current.decode("utf-8-sig")
    if current_text.splitlines()[0] != CURRENT_HEADER:
        raise RuntimeError("unexpected header in the current Choice beef file")

    (RAW / "choice_beef_historical.csv").write_text(historical_text, encoding="utf-8")
    (RAW / "choice_beef_current.csv").write_text(current_text, encoding="utf-8")
    source = {
        "source": "USDA Economic Research Service, Meat Price Spreads",
        "source_page": SOURCE_PAGE,
        "retrieved": date.today().isoformat(),
        "files": {
            "choice_beef_historical.csv": {
                "url": HISTORICAL_URL,
                "download_sha256": hashlib.sha256(historical).hexdigest(),
                "note": "Choice beef rows of the historical monthly file, as published",
                "rows": len(historical_text.splitlines()) - 1,
            },
            "choice_beef_current.csv": {
                "url": CURRENT_URL,
                "download_sha256": hashlib.sha256(current).hexdigest(),
                "note": "whole file with the byte order mark removed",
                "rows": len(current_text.splitlines()) - 1,
            },
        },
    }
    (RAW / "source.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    for name, entry in source["files"].items():
        print(f"{name:<28} {entry['rows']:>6} rows")


if __name__ == "__main__":
    main()
