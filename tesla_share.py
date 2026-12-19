#!/usr/bin/env python3
"""Monthly Tesla share of Colorado EV registrations.

Input: Atlas EV Hub state registration CSV (Colorado).
Output: output/tesla_share_monthly.csv and output/tesla_share_monthly.png
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

REQUIRED = [
    "Registration Date", "Vehicle Make", "Vehicle Model Year", "Drivetrain Type",
    "Vehicle GVWR Category", "Vehicle Count", "Latest DMV Snapshot Flag",
]


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"ZIP Code": str}, low_memory=False)
    df.columns = df.columns.str.strip()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        sys.exit(f"Missing columns: {missing}\nFound: {list(df.columns)}")
    df["Vehicle Make"] = df["Vehicle Make"].astype(str).str.strip().str.upper()
    df["Drivetrain Type"] = df["Drivetrain Type"].astype(str).str.strip().str.upper()
    df["Vehicle Count"] = pd.to_numeric(df["Vehicle Count"], errors="coerce").fillna(0)
    return df


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path, help="path to the Colorado registration CSV")
    p.add_argument("--drivetrain", nargs="+", default=["BEV", "PHEV"],
                   help="drivetrain types to include (default: BEV PHEV)")
    p.add_argument("--all-snapshots", action="store_true",
                   help="use every snapshot instead of only the latest (double counts vehicles)")
    p.add_argument("--light-duty", action="store_true", help="light-duty vehicles only")
    p.add_argument("--new-only", action="store_true",
                   help="heuristic: keep model year >= registration year - 1 and <= year + 1")
    p.add_argument("--date-format", default="%m/%d/%y", help="registration date format")
    p.add_argument("--min-count", type=int, default=50,
                   help="drop months with fewer total registrations from the chart")
    p.add_argument("--out", type=Path, default=Path("output"))
    a = p.parse_args()

    df = load(a.csv)
    print(f"Rows loaded: {len(df):,}")
    print("Drivetrain types:", df["Drivetrain Type"].value_counts().to_dict())

    if not a.all_snapshots:
        latest = df["Latest DMV Snapshot Flag"].astype(str).str.upper().eq("TRUE")
        df = df[latest]
        print(f"Latest snapshot only: {len(df):,} rows")

    df = df[df["Drivetrain Type"].isin([d.upper() for d in a.drivetrain])]
    if a.light_duty:
        df = df[df["Vehicle GVWR Category"].astype(str).str.startswith("Light-Duty")]
    if df.empty:
        sys.exit("No rows left after filters. Check --drivetrain against the values printed above.")

    df = df.assign(reg=pd.to_datetime(df["Registration Date"], format=a.date_format, errors="coerce"))
    bad = df["reg"].isna().mean()
    if bad:
        print(f"Warning: {bad:.1%} of registration dates failed to parse with {a.date_format!r}")
    df = df.dropna(subset=["reg"])

    if a.new_only:
        my = pd.to_numeric(df["Vehicle Model Year"], errors="coerce")
        yr = df["reg"].dt.year
        df = df[(my >= yr - 1) & (my <= yr + 1)]
        print(f"--new-only kept {len(df):,} rows")

    df["month"] = df["reg"].dt.to_period("M")
    total = df.groupby("month")["Vehicle Count"].sum().rename("total")
    tesla = (df[df["Vehicle Make"] == "TESLA"].groupby("month")["Vehicle Count"].sum()
             .rename("tesla"))
    m = pd.concat([total, tesla], axis=1).fillna(0)
    m.index = m.index.to_timestamp()
    m = m.asfreq("MS", fill_value=0)  # calendar-complete so rolling windows span 3 real months
    m["share"] = m["tesla"] / m["total"]
    # 3-month pooled share (sum then divide) smooths small months correctly
    m["share_3mo"] = m["tesla"].rolling(3).sum() / m["total"].rolling(3).sum()

    a.out.mkdir(parents=True, exist_ok=True)
    m.to_csv(a.out / "tesla_share_monthly.csv", index_label="month")

    plot = m[m["total"] >= a.min_count]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax2 = ax.twinx()
    ax2.bar(plot.index, plot["total"], width=25, color="#d9d9d9", zorder=1)
    ax2.set_ylabel("Total EV registrations / month", color="#888")
    ax.set_zorder(ax2.get_zorder() + 1)
    ax.patch.set_visible(False)
    ax.plot(plot.index, plot["share"], color="#e82127", alpha=0.35, lw=1.2, label="Monthly")
    ax.plot(plot.index, plot["share_3mo"], color="#e82127", lw=2.4, label="3-month pooled")
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylabel("Tesla share")
    scope = "/".join(a.drivetrain)
    ax.set_title(f"Tesla share of Colorado {scope} registrations by registration month")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(a.out / "tesla_share_monthly.png", dpi=150)

    print(plot[["total", "tesla", "share", "share_3mo"]].tail(12).round(3).to_string())
    print(f"\nWrote {a.out/'tesla_share_monthly.csv'} and {a.out/'tesla_share_monthly.png'}")


if __name__ == "__main__":
    main()
