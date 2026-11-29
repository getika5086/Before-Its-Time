# Before Its Time

Pipeline for a public library of lapsed US patents whose stated constraints may have cleared. Requirements: [the BRD](Before%20Its%20Time%20—%20Business%20Requirements%20Document.md).

## Status

Milestone 1 (data spike), first part: P1 ingest and P2 scope filter, with the funnel report.

| Module | BRD stage |
| --- | --- |
| `src/bit/maintfee.py` | P1: parse the maintenance fee file, find patents that lapsed and were not reinstated |
| `src/bit/snapshot.py` | P1/R4: source checksums and the lapsed-patent list |
| `src/bit/cpc.py` | P2: CPC scope (any code in scope; primary = first inventive code) |
| `src/bit/funnel.py` | M1 funnel: counts per step, per class and per area |
| `config/event_codes.json` | Which event codes mean expiry and reinstatement (confirmed against the code list in the fee zip) |
| `config/scope.json` | v1 classes, minimum grant year, public area labels |

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

## Source snapshot

v1 is built once from a fixed snapshot (BRD: One-time build changes). Download these by hand from the USPTO Open Data Portal (needs a free USPTO.gov account) into `data/raw/`:

- `MaintFeeEvents_20261124.zip` from [maintenance fee events (ptmnfee2)](https://data.uspto.gov/bulkdata/datasets/ptmnfee2). Each file is cumulative, so only the newest is needed.
- `g_cpc_current.tsv.zip` from [PatentsView granted-patent tables (pvgpatdis)](https://data.uspto.gov/bulkdata/datasets/pvgpatdis)

## Running the spike

```bash
.venv/bin/bit codes data/raw/MaintFeeEvents_20261124.zip
.venv/bin/bit spike --maintfee data/raw/MaintFeeEvents_20261124.zip --cpc data/raw/g_cpc_current.tsv
```

Output goes to `data/runs/<run-id>/`: `funnel.md`, `funnel.json`, `lapsed.csv`, `in_scope.csv`. Takes about 4 minutes.

## Next in M1

- Pull full text for a 100-patent sample (P3), with the text-quality check
- Label the golden set (about 150 patents)
- Cost per 1,000 patents through P5–P10
