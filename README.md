# Colorado-EV-Registrations
Analyzing Colorado Electric Vehicle Registration Time Series &amp; Make/Model

Monthly Tesla share of Colorado EV registrations, from the Atlas EV Hub
Colorado registration file (source: Colorado Energy Office / Colorado DMV).

## Setup
```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
Download the Colorado CSV from https://www.atlasevhub.com/materials/state-ev-registration-data/
into `data/raw/` (not committed; check Atlas's license before redistributing).

## Run
```
python src/tesla_share.py data/raw/colorado.csv
python src/tesla_share.py data/raw/colorado.csv --drivetrain BEV --new-only --light-duty
```
Outputs land in `output/` (gitignored): a monthly CSV and a PNG chart.

## Method notes
- Each file holds multiple DMV snapshots of the same vehicles. Default uses only the
  latest snapshot (`Latest DMV Snapshot Flag` = TRUE); summing all snapshots double counts.
- `Registration Date` is the date on the DMV record, or the snapshot date if missing.
  It can be a re-registration of a used vehicle, so the default series is "EVs by
  registration month", not strictly first-time sales. `--new-only` applies a model-year
  heuristic to approximate new registrations.
- Latest-snapshot-only means older months only include vehicles still registered
  (survivorship bias); early-month shares are noisy.
- Dates parse as M/D/YY by default (`--date-format` to change).
