#!/usr/bin/env python3
"""Current Colorado EV registrations (most recent DMV snapshot only).

Input: output of src/aggregate_stock.py (all snapshots, small file).
Keeps only the latest snapshot, i.e. vehicles registered as of that date, then:
  - ranks makes by registered EVs (with share of total)
  - shows Tesla's share by vehicle model year
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path, help="stock file from aggregate_stock.py")
    p.add_argument("--snapshot-id", type=int, help="use this snapshot instead of the latest")
    p.add_argument("--drivetrain", nargs="+", default=["BEV", "PHEV"])
    p.add_argument("--light-duty", action="store_true")
    p.add_argument("--top", type=int, default=15, help="makes to chart")
    p.add_argument("--min-year", type=int, default=2012, help="earliest model year to chart")
    p.add_argument("--out", type=Path, default=Path("output"))
    a = p.parse_args()

    df = pd.read_csv(a.csv, low_memory=False)
    sid = a.snapshot_id if a.snapshot_id is not None else df["Snapshot ID"].max()
    df = df[df["Snapshot ID"] == sid]
    label = df["Snapshot Date"].iloc[0] if len(df) else "?"
    print(f"Snapshot ID {sid} (date label: {label})")

    print("Drivetrain types:", df["Drivetrain Type"].value_counts().to_dict())
    df = df[df["Drivetrain Type"].isin([d.upper() for d in a.drivetrain])]
    if a.light_duty:
        df = df[df["Vehicle GVWR Category"].astype(str).str.startswith("Light-Duty")]
    if df.empty:
        sys.exit("No rows after filters.")

    total = df["Vehicle Count"].sum()
    by_make = (df.groupby("Vehicle Make")["Vehicle Count"].sum()
               .sort_values(ascending=False).rename("registered").to_frame())
    by_make["share"] = by_make["registered"] / total

    df = df.assign(my=pd.to_numeric(df["Vehicle Model Year"], errors="coerce"))
    my = df.dropna(subset=["my"]).groupby("my")["Vehicle Count"].sum().rename("total").to_frame()
    my["tesla"] = (df[df["Vehicle Make"] == "TESLA"].dropna(subset=["my"])
                   .groupby("my")["Vehicle Count"].sum())
    my = my.fillna(0)
    my["tesla_share"] = my["tesla"] / my["total"]
    my.index = my.index.astype(int)

    a.out.mkdir(parents=True, exist_ok=True)
    by_make.to_csv(a.out / "current_registrations_by_make.csv", index_label="make")
    my.to_csv(a.out / "current_tesla_share_by_model_year.csv", index_label="model_year")

    top = by_make.head(a.top).iloc[::-1]
    mychart = my[my.index >= a.min_year]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.8))
    colors = ["#e82127" if m == "TESLA" else "#9aa5b1" for m in top.index]
    ax1.barh(top.index, top["registered"], color=colors)
    for y, (r, s) in enumerate(zip(top["registered"], top["share"])):
        ax1.text(r, y, f" {s:.1%}", va="center", fontsize=8)
    ax1.set_title(f"Registered EVs by make (snapshot {label})")
    ax1.set_xlabel("Registered vehicles")
    ax3 = ax2.twinx()
    ax3.bar(mychart.index, mychart["total"], color="#e6e6e6", zorder=1)
    ax3.set_ylabel("EVs registered (model year)", color="#888")
    ax2.set_zorder(ax3.get_zorder() + 1)
    ax2.patch.set_visible(False)
    ax2.plot(mychart.index, mychart["tesla_share"], color="#e82127", lw=2.4, marker="o", ms=4)
    ax2.set_ylim(0, 1)
    ax2.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax2.set_ylabel("Tesla share")
    ax2.set_xlabel("Vehicle model year")
    ax2.set_title("Tesla share of currently registered EVs, by model year")
    fig.tight_layout()
    fig.savefig(a.out / "current_registrations.png", dpi=150)

    tesla_total = by_make.loc["TESLA", "registered"] if "TESLA" in by_make.index else 0
    print(f"\nTotal registered ({'/'.join(a.drivetrain)}): {total:,.0f}")
    print(f"Tesla: {tesla_total:,.0f} ({tesla_total/total:.1%})")
    print("\nTop makes:")
    print(by_make.head(10).assign(share=lambda d: d["share"].map("{:.1%}".format)).to_string())
    print(f"\nWrote files to {a.out.resolve()}")


if __name__ == "__main__":
    main()
