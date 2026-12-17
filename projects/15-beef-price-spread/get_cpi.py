"""Download the consumer price index used to state the spreads in real cents.

    python get_cpi.py

Series: CPIAUCSL, Consumer Price Index for All Urban Consumers, all items, US city
average, seasonally adjusted, 1982 to 1984 = 100. The source is the US Bureau of
Labor Statistics; the file comes from FRED at the Federal Reserve Bank of St. Louis.

    https://fred.stlouisfed.org/series/CPIAUCSL

The committed file was downloaded on 2026-12-16. Running this script replaces it
with the latest vintage, so later numbers can differ from the README (the
seasonally adjusted CPI is revised). The URL, retrieval date and SHA-256 of the
download are written to data/raw/cpi_source.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from beef_spread.real import CPI_SERIES  # noqa: E402

RAW = ROOT / "data" / "raw"
SOURCE_PAGE = f"https://fred.stlouisfed.org/series/{CPI_SERIES}"
URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={CPI_SERIES}"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=60) as response:
        payload = response.read()
    text = payload.decode("utf-8")
    header = text.splitlines()[0]
    if header != f"observation_date,{CPI_SERIES}":
        raise RuntimeError(f"unexpected response for {CPI_SERIES}: {header[:80]!r}")
    (RAW / f"{CPI_SERIES}.csv").write_text(text, encoding="utf-8")
    rows = text.splitlines()[1:]
    source = {
        "source": "US Bureau of Labor Statistics, via FRED (Federal Reserve Bank of St. Louis)",
        "series": CPI_SERIES,
        "source_page": SOURCE_PAGE,
        "url": URL,
        "retrieved": date.today().isoformat(),
        "download_sha256": hashlib.sha256(payload).hexdigest(),
        "rows": len(rows),
        "first_month": rows[0][:7],
        "last_month": rows[-1][:7],
        "blank_months": [row[:7] for row in rows if row.rstrip().endswith(",")],
    }
    (RAW / "cpi_source.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(source, indent=2))


if __name__ == "__main__":
    main()
