# Colorado-EV-Registrations

Analyzing Tesla's share of Colorado electric vehicle registrations, and the make/model mix of EVs currently registered in the state.

**Data:** Atlas EV Hub Colorado registration file (source: Colorado Energy Office / Colorado DMV).
**Headline:** in the December 2026 snapshot, Tesla is roughly 29% of currently registered Colorado EVs (BEV + PHEV). Rerun `current_registrations.py` for exact figures.

## Charts

### Tesla share of registered EVs over time
![Tesla share of Colorado EV registrations by DMV snapshot](images/tesla_stock_share.png)

### Make share trend by snapshot
![Make share of Colorado EV registrations by DMV snapshot](images/make_share_trend.png)

### Current registrations (latest snapshot)
![Registered EVs by make and Tesla share by model year](images/current_registrations.png)

## What the data is

The raw file contains many **DMV snapshots**. Each snapshot is a full list of vehicles registered in Colorado as of one date, so a vehicle that stays registered appears once per snapshot. Consequences:

- Never sum the raw file across snapshots; that counts each vehicle many times.
- `Registration Date` reflects the current registration period (Colorado renews annually), not a vehicle's first registration. In the latest snapshot almost every date falls in the past ~12 months, so it cannot give a registration history.
- First-time registrations per month cannot be recovered without VINs. Use snapshot comparisons instead (below).

## Setup

```
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Download the Colorado CSV from https://www.atlasevhub.com/materials/state-ev-registration-data/ into `data/raw/` (gitignored; check Atlas's license before redistributing). Suggested name: `data/raw/atlas-co-ev-registrations-YYYY-MM-DD.csv`.

## Pipeline

**1. Shrink the raw file** (hundreds of MB to a few MB; streams in chunks, low memory):
```
python3 src/aggregate_stock.py data/raw/<raw-file>.csv --out data/processed/co-ev-stock-by-snapshot.csv
```
Keeps all snapshots, summed by snapshot x make x drivetrain x GVWR category x model year. Prints the snapshot count and first/last snapshot dates; check that they look right.

**2a. Tesla share over time** (all snapshots):
```
python3 src/tesla_stock_share.py data/processed/co-ev-stock-by-snapshot.csv
```
Writes `output/tesla_stock_share.csv` and `.png`: Tesla's share of registered EVs at each snapshot, plus its share of net additions between snapshots (noisy; deregistrations net out).

**2b. Current registrations** (latest snapshot only):
```
python3 src/current_registrations.py data/processed/co-ev-stock-by-snapshot.csv
```
Writes the make ranking, Tesla share by model year, and a two-panel chart to `output/`.

**2c. Make share trend** (every make, every snapshot):
```
python3 src/make_share_trend.py data/processed/co-ev-stock-by-snapshot.csv --makes tesla nissan chevrolet ford --stacked
```
Writes wide and long CSVs plus `make_share_trend.png` (and `make_share_stacked.png` with `--stacked`). Without `--makes` it charts the top 8 makes in the latest snapshot.

Common options: `--drivetrain BEV` (default `BEV PHEV`), `--light-duty`, `--out <folder>`. `current_registrations.py` also takes `--snapshot-id`, `--top`, `--min-year`.

## Scripts

| File | Purpose |
|---|---|
| `src/aggregate_stock.py` | Raw CSV to small all-snapshot aggregate |
| `src/tesla_stock_share.py` | Tesla share by snapshot (time series) |
| `src/current_registrations.py` | Latest-snapshot makes and Tesla share by model year |
| `src/make_share_trend.py` | Share of registered EVs by make at every snapshot (trend chart + wide/long CSVs) |
| `src/aggregate.py`, `src/tesla_share.py` | Earlier latest-snapshot-by-registration-month view; kept for reference, not a valid history (see "What the data is") |

## Caveats

- Stock series reflect vehicles registered at each date. Vehicles that left Colorado or the fleet are absent from later snapshots.
- Model-year views undercount older model years for the same reason.
- Snapshot dates are parsed as M/D/YYYY unless a value above 12 shows D/M; ambiguous files trigger a warning.
- Make names are uppercased and trimmed but not otherwise normalized.

## Data license and attribution

Registration data is from Atlas Public Policy's EV Hub (Open Vehicle Registration Initiative), sourced from the Colorado Energy Office and Colorado DMV. Check Atlas's license terms before redistributing the raw file; this repo commits only aggregated counts.
