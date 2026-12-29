"""Download the factor files from the Kenneth R. French Data Library.

Source: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
Files (monthly and daily for each): Fama/French 3 Factors, Momentum Factor (Mom),
Fama/French 5 Factors (2x3). Copyright Eugene F. Fama and Kenneth R. French.

The script writes two tidy files to data/raw, in percent, and records in
data/raw/SOURCES.json the URL, the retrieval date, the first line of each file
(which names the CRSP vintage) and a SHA256 checksum of each download.

French revises the history when CRSP is updated, so a fresh download can move the
numbers a little. run.py reads the committed files and does not download.

Run:  python get_data.py
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from volman.french import parse_french_csv  # noqa: E402

RAW = ROOT / "data" / "raw"
BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = {
    ("monthly", "ff3"): "F-F_Research_Data_Factors_CSV.zip",
    ("daily", "ff3"): "F-F_Research_Data_Factors_daily_CSV.zip",
    ("monthly", "mom"): "F-F_Momentum_Factor_CSV.zip",
    ("daily", "mom"): "F-F_Momentum_Factor_daily_CSV.zip",
    ("monthly", "ff5"): "F-F_Research_Data_5_Factors_2x3_CSV.zip",
    ("daily", "ff5"): "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
}
# Columns kept from each file. Mkt-RF, SMB and HML come from the 3 factor file, which
# starts in 1926; the 5 factor file starts in 1963 and its SMB is built differently.
KEEP = {"ff3": ["Mkt-RF", "SMB", "HML", "RF"], "mom": ["Mom"], "ff5": ["RMW", "CMA"]}


def fetch(name: str) -> tuple[str, str]:
    request = urllib.request.Request(BASE + name, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        blob = response.read()
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        text = archive.read(archive.namelist()[0]).decode("latin-1")
    return text, hashlib.sha256(blob).hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    sources = {"retrieved": dt.date.today().isoformat(), "base_url": BASE, "files": {}}
    frames = {"monthly": [], "daily": []}
    for (frequency, key), name in FILES.items():
        text, digest = fetch(name)
        frame = parse_french_csv(text, frequency)
        frame.columns = ["Mom" if c.upper() == "MOM" else c for c in frame.columns]
        frames[frequency].append(frame[KEEP[key]])
        sources["files"][name] = {
            "sha256_of_zip": digest,
            "first_line": text.splitlines()[0].strip(),
            "rows": len(frame),
            "first": str(frame.index[0].date()),
            "last": str(frame.index[-1].date()),
        }
        print(f"{name}: {len(frame)} {frequency} rows, {frame.index[0].date()} to {frame.index[-1].date()}")
    monthly = pd.concat(frames["monthly"], axis=1)
    daily = pd.concat(frames["daily"], axis=1)
    monthly.to_csv(RAW / "french_factors_monthly_pct.csv", float_format="%.2f")
    daily.to_csv(RAW / "french_factors_daily_pct.csv.xz", float_format="%.2f")
    (RAW / "SOURCES.json").write_text(json.dumps(sources, indent=2) + "\n")


if __name__ == "__main__":
    main()
