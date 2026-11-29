# Before Its Time

Pipeline for a public library of lapsed US patents whose stated constraints may have cleared. Requirements: [the BRD](Before%20Its%20Time%20—%20Business%20Requirements%20Document.md).

## Status

Milestone 1 (data spike), first part: P1 ingest and P2 scope filter, with the funnel report.

| Module | BRD stage |
| --- | --- |
| `src/bit/maintfee.py` | P1: parse the maintenance fee file, find patents that lapsed and were not reinstated |
| `src/bit/snapshot.py` | P1/R4: source checksums, lapse diff against the previous run |
| `src/bit/cpc.py` | P2: CPC scope (any code in scope; primary = first inventive code) |
| `src/bit/funnel.py` | M1 funnel: counts per step, per class and per area |
| `config/event_codes.json` | Which event codes mean expiry and reinstatement (**unconfirmed** until checked against the USPTO data dictionary) |
| `config/scope.json` | v1 classes, minimum grant year, public area labels |

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

## Getting an ODP API key

Both sources are on the USPTO Open Data Portal (ODP), which has required a USPTO.gov account since June 18, 2026. PatentsView bulk tables moved there in March 2026.

1. Create a USPTO.gov account at account.uspto.gov and set up multi-factor authentication.
2. Complete the ODP registration at data.uspto.gov/support/universal-registration.
3. Get an API key at data.uspto.gov/apikey.
4. Put it in a `.env` file in this folder (git-ignored): `USPTO_API_KEY=...`

## Running the spike

```bash
.venv/bin/bit download maintfee --list
.venv/bin/bit download maintfee
.venv/bin/bit download cpc
.venv/bin/bit codes data/raw/<maintfee file>
.venv/bin/bit spike --maintfee data/raw/<maintfee file> --cpc data/raw/<g_cpc_current file>
```

Sources: [maintenance fee events (ptmnfee2)](https://data.uspto.gov/bulkdata/datasets/ptmnfee2) and [PatentsView granted-patent tables (pvgpatdis)](https://data.uspto.gov/bulkdata/datasets/pvgpatdis). You can also download them by hand from those pages into `data/raw/`.

Output goes to `data/runs/<run-id>/`: `funnel.md`, `funnel.json`, `lapsed.csv`, `in_scope.csv`. Pass `--previous data/runs/<old-run-id>` to get the newly lapsed and reinstated lists.

## Next in M1

- Confirm event codes from `bit codes` output against the data dictionary
- Pull full text for a 100-patent sample (P3), with the text-quality check
- Label the golden set (about 150 patents)
- Cost per 1,000 patents through P5–P10
