#!/usr/bin/env python3
"""Tesla share of Colorado EVs across DMV snapshots.

Input: output of src/aggregate_stock.py.
Series 1: Tesla share of all registered EVs at each snapshot (stock).
Series 2: Tesla share of net additions between consecutive snapshots
          (change in counts; deregistrations net out, so it is noisy).
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def parse_snapshot_dates(s: pd.Series) -> pd.Series:
    parts = s.astype(str).str.extract(r"(\d{1,2})/(\d{1,2})/\d{2,4}").astype(float)
    if (parts[0] > 12).any():
        dayfirst = True
    elif (parts[1] > 12).any():
        dayfirst = False
    else:
        dayfirst = False
        print("Warning: snapshot dates are ambiguous (D/M vs M/D); assuming M/D. "
              "Verify the printed snapshot dates.")
    return pd.to_datetime(s, dayfirst=dayfirst, format="mixed", errors="coerce")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--drivetrain", nargs="+", default=["BEV", "PHEV"])
    p.add_argument("--light-duty", action="store_true")
    p.add_argument("--out", type=Path, default=Path("output"))
    a = p.parse_args()

    df = pd.read_csv(a.csv, low_memory=False)
    print("Drivetrain types:", df["Drivetrain Type"].value_counts().to_dict())
    df = df[df["Drivetrain Type"].isin([d.upper() for d in a.drivetrain])]
    if a.light_duty:
        df = df[df["Vehicle GVWR Category"].astype(str).str.startswith("Light-Duty")]
    if df.empty:
        sys.exit("No rows after filters.")
    df["date"] = parse_snapshot_dates(df["Snapshot Date"])
    df = df.dropna(subset=["date"])

    g = df.groupby(["Snapshot ID", "date"])
    total = g["Vehicle Count"].sum().rename("total")
    tesla = df[df["Vehicle Make"] == "TESLA"].groupby(["Snapshot ID", "date"])["Vehicle Count"].sum().rename("tesla")
    m = pd.concat([total, tesla], axis=1).fillna(0).reset_index().sort_values("date")
    m["share"] = m["tesla"] / m["total"]
    m["d_total"] = m["total"].diff()
    m["d_tesla"] = m["tesla"].diff()
    m["net_add_share"] = (m["d_tesla"] / m["d_total"]).where(m["d_total"] > 0)
    m["net_add_share_3"] = (m["d_tesla"].rolling(3).sum() / m["d_total"].rolling(3).sum()).where(
        m["d_total"].rolling(3).sum() > 0)

    a.out.mkdir(parents=True, exist_ok=True)
    m.to_csv(a.out / "tesla_stock_share.csv", index=False)

    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax2 = ax.twinx()
    ax2.fill_between(m["date"], m["total"], color="#e6e6e6", zorder=1)
    ax2.set_ylabel("EVs registered (snapshot stock)", color="#888")
    ax.set_zorder(ax2.get_zorder() + 1)
    ax.patch.set_visible(False)
    ax.plot(m["date"], m["share"], color="#e82127", lw=2.4, label="Share of EV stock")
    ax.plot(m["date"], m["net_add_share_3"], color="#333", lw=1.4, ls="--",
            label="Share of net additions (3-snapshot)")
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylabel("Tesla share")
    ax.set_title(f"Tesla share of Colorado {'/'.join(a.drivetrain)} registrations by DMV snapshot")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(a.out / "tesla_stock_share.png", dpi=150)

    show = m[["Snapshot ID", "date", "total", "tesla", "share", "net_add_share_3"]].tail(15).copy()
    show[["share", "net_add_share_3"]] = show[["share", "net_add_share_3"]].round(3)
    print(show.to_string(index=False))
    print(f"\nWrote {a.out/'tesla_stock_share.csv'} and {a.out/'tesla_stock_share.png'}")


if __name__ == "__main__":
    main()
