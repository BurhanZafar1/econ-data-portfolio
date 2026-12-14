"""Download the raw FRED series used by this project into data/raw/.

    python get_data.py

The committed soybean, meal and oil files in data/raw/ were downloaded on
2026-12-08, the CPI file on 2026-12-10 and the corn and wheat files on
2026-12-13. Running this script replaces them with the latest
vintage, so later numbers can differ from the README (the IMF revises recent
months).

Source pages:
    https://fred.stlouisfed.org/series/PSOYBUSDM  (soybeans)
    https://fred.stlouisfed.org/series/PSMEAUSDM  (soybean meal)
    https://fred.stlouisfed.org/series/PSOILUSDM  (soybean oil)
    https://fred.stlouisfed.org/series/CPIAUCSL   (consumer price index, the deflator)
    https://fred.stlouisfed.org/series/PMAIZMTUSDM  (corn)
    https://fred.stlouisfed.org/series/PWHEAMTUSDM  (wheat)
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from crush_margin.data import ALL_SERIES  # noqa: E402
from crush_margin.real import CPI_SERIES  # noqa: E402
from crush_margin.volatility import GRAIN_SERIES  # noqa: E402

RAW = ROOT / "data" / "raw"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"


def download(series: str, target: Path) -> None:
    """Fetch one fredgraph.csv file and check that it looks like FRED output."""
    with urllib.request.urlopen(URL.format(series=series), timeout=60) as response:
        text = response.read().decode("utf-8")
    header = text.splitlines()[0]
    if not header.endswith(series):
        raise RuntimeError(f"unexpected response for {series}: {header[:80]!r}")
    target.write_text(text, encoding="utf-8")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for series in (*ALL_SERIES, CPI_SERIES, *GRAIN_SERIES):
        target = RAW / f"{series}.csv"
        download(series, target)
        rows = len(target.read_text(encoding="utf-8").splitlines()) - 1
        print(f"{series:<12} {rows:>6} rows -> {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
