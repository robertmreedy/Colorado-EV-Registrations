#!/usr/bin/env python3
"""Aggregate ALL DMV snapshots of the raw Atlas Colorado CSV into a small file.

Streams the raw file in chunks and sums Vehicle Count by snapshot x make x
drivetrain x GVWR category x model year. Registration date and ZIP are dropped.
Output feeds src/tesla_stock_share.py.
"""
import argparse
from pathlib import Path

import pandas as pd

USECOLS = ["DMV Snapshot ID", "DMV Snapshot (Date)", "Vehicle Make", "Drivetrain Type",
           "Vehicle GVWR Category", "Vehicle Model Year", "Vehicle Count"]
KEYS = ["Snapshot ID", "Snapshot Date", "Vehicle Make", "Drivetrain Type",
        "Vehicle GVWR Category", "Vehicle Model Year"]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--out", type=Path, default=Path("data/processed/co-ev-stock-by-snapshot.csv"))
    p.add_argument("--chunksize", type=int, default=500_000)
    a = p.parse_args()

    parts, seen = [], 0
    for chunk in pd.read_csv(a.csv, usecols=USECOLS, chunksize=a.chunksize, low_memory=False):
        seen += len(chunk)
        chunk = chunk.rename(columns={"DMV Snapshot ID": "Snapshot ID"})
        chunk["Snapshot Date"] = (chunk["DMV Snapshot (Date)"].astype(str)
                                  .str.extract(r"(\d{1,2}/\d{1,2}/\d{2,4})")[0])
        chunk["Vehicle Make"] = chunk["Vehicle Make"].astype(str).str.strip().str.upper()
        chunk["Drivetrain Type"] = chunk["Drivetrain Type"].astype(str).str.strip().str.upper()
        chunk["Vehicle Count"] = pd.to_numeric(chunk["Vehicle Count"], errors="coerce").fillna(0)
        parts.append(chunk.groupby(KEYS, dropna=False)["Vehicle Count"].sum().reset_index())
        print(f"  read {seen:,} rows", end="\r")

    out = pd.concat(parts).groupby(KEYS, dropna=False)["Vehicle Count"].sum().reset_index()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.out, index=False)
    snaps = out[["Snapshot ID", "Snapshot Date"]].drop_duplicates().sort_values("Snapshot ID")
    print(f"\n{seen:,} raw rows -> {len(out):,} rows, {a.out.stat().st_size/1e6:.1f} MB: {a.out}")
    print(f"{len(snaps)} snapshots. First/last:")
    print(pd.concat([snaps.head(3), snaps.tail(3)]).drop_duplicates().to_string(index=False))


if __name__ == "__main__":
    main()
