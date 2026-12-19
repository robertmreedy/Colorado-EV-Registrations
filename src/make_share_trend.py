#!/usr/bin/env python3
"""Share of Colorado registered EVs by make, at every DMV snapshot.

Input: output of src/aggregate_stock.py.
For each snapshot: make's registered EVs / all registered EVs (after filters).
Outputs (in --out):
  make_share_by_snapshot_wide.csv   one row per snapshot, one column per make
  make_share_by_snapshot_long.csv   snapshot, make, registered, share (tidy; good for Observable)
  make_share_trend.png              line chart (add --stacked for a stacked-area version too)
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
    p.add_argument("--makes", nargs="+", help="makes to chart (default: top N in the latest snapshot)")
    p.add_argument("--top", type=int, default=8, help="how many makes to chart when --makes is not given")
    p.add_argument("--drivetrain", nargs="+", default=["BEV", "PHEV"])
    p.add_argument("--light-duty", action="store_true")
    p.add_argument("--min-total", type=int, default=100,
                   help="drop snapshots with fewer total EVs than this (too noisy)")
    p.add_argument("--stacked", action="store_true", help="also write a stacked-area chart")
    p.add_argument("--out", type=Path, default=Path("output"))
    a = p.parse_args()

    df = pd.read_csv(a.csv, low_memory=False)
    df = df[df["Drivetrain Type"].isin([d.upper() for d in a.drivetrain])]
    if a.light_duty:
        df = df[df["Vehicle GVWR Category"].astype(str).str.startswith("Light-Duty")]
    if df.empty:
        sys.exit("No rows after filters.")
    df["date"] = parse_snapshot_dates(df["Snapshot Date"])
    df = df.dropna(subset=["date"])

    counts = (df.groupby(["Snapshot ID", "date", "Vehicle Make"])["Vehicle Count"].sum()
              .rename("registered").reset_index())
    totals = counts.groupby(["Snapshot ID", "date"])["registered"].transform("sum")
    counts["share"] = counts["registered"] / totals
    counts["snapshot_total"] = totals
    counts = counts[counts["snapshot_total"] >= a.min_total].sort_values(["date", "Vehicle Make"])
    if counts.empty:
        sys.exit(f"All snapshots have fewer than {a.min_total} EVs; lower --min-total.")

    latest = counts[counts["date"] == counts["date"].max()].sort_values("registered", ascending=False)
    if a.makes:
        makes = [m.upper() for m in a.makes]
        missing = [m for m in makes if m not in set(counts["Vehicle Make"])]
        if missing:
            print(f"Warning: not found in data: {missing}")
            makes = [m for m in makes if m not in missing]
    else:
        makes = latest["Vehicle Make"].head(a.top).tolist()
    if not makes:
        sys.exit("No makes to chart.")

    wide = counts.pivot_table(index=["Snapshot ID", "date"], columns="Vehicle Make",
                              values="share", fill_value=0).reset_index()
    a.out.mkdir(parents=True, exist_ok=True)
    wide.to_csv(a.out / "make_share_by_snapshot_wide.csv", index=False)
    counts.rename(columns={"date": "snapshot_date", "Vehicle Make": "make"}).to_csv(
        a.out / "make_share_by_snapshot_long.csv", index=False)

    chart = wide.set_index("date")
    fig, ax = plt.subplots(figsize=(11.5, 6))
    cmap = plt.get_cmap("tab10")
    i = 0
    for mk in makes:
        if mk not in chart.columns:
            continue
        if mk == "TESLA":
            ax.plot(chart.index, chart[mk], color="#e82127", lw=3, label=mk.title(), zorder=5)
        else:
            ax.plot(chart.index, chart[mk], color=cmap(i % 10), lw=1.8, label=mk.title())
            i += 1
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylabel("Share of registered EVs")
    ax.set_title(f"Make share of Colorado {'/'.join(a.drivetrain)} registrations, by DMV snapshot")
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(a.out / "make_share_trend.png", dpi=150)

    if a.stacked:
        s = chart[[m for m in makes if m in chart.columns]].copy()
        s["Other"] = (1 - s.sum(axis=1)).clip(lower=0)
        fig2, ax2 = plt.subplots(figsize=(11.5, 6))
        cols = ["#e82127" if c == "TESLA" else ("#cccccc" if c == "Other" else cmap(j % 10))
                for j, c in enumerate(s.columns)]
        ax2.stackplot(s.index, s.T.values, labels=[c.title() for c in s.columns], colors=cols)
        ax2.set_ylim(0, 1)
        ax2.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        ax2.set_title("Make mix of Colorado EV registrations, by DMV snapshot")
        ax2.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
        fig2.tight_layout()
        fig2.savefig(a.out / "make_share_stacked.png", dpi=150)

    first, last = chart.index.min(), chart.index.max()
    print(f"{chart.shape[0]} snapshots, {first.date()} to {last.date()}")
    summary = pd.DataFrame({
        "first": chart.loc[first, [m for m in makes if m in chart.columns]],
        "last": chart.loc[last, [m for m in makes if m in chart.columns]]})
    summary["change_pts"] = (summary["last"] - summary["first"]) * 100
    print((summary[["first", "last"]].mul(100).round(1).assign(change_pts=summary["change_pts"].round(1))
           ).to_string())
    print(f"\nWrote files to {a.out.resolve()}")


if __name__ == "__main__":
    main()
