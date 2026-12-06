# Before Its Time

Pipeline for a public library of lapsed US patents whose stated constraints may have cleared. Requirements: [the BRD](Before%20Its%20Time%20—%20Business%20Requirements%20Document.md).

## Status

The whole pipeline runs end to end and generates the static website. Only grant years 1999 and 2013 have been read so far.

| Module | BRD stage |
| --- | --- |
| `src/bit/maintfee.py` | P1: parse the maintenance fee file, find patents that lapsed and were not reinstated |
| `src/bit/snapshot.py` | P1/R4: source checksums and the lapsed-patent list |
| `src/bit/cpc.py` | P2: CPC scope (any code in scope; primary = first inventive code) |
| `src/bit/funnel.py` | M1 funnel: counts per step, per class and per area |
| `src/bit/text.py`, `prescreen.py`, `sample.py` | P3/P4: read PatentsView text tables, keyword pre-screen |
| `src/bit/judge.py` | P5 (S1): free local model (Ollama, llama3.2:3b) decides which flagged sentences are real limits |
| `src/bit/plain.py` | P9: plain-language titles from the same local model |
| `src/bit/curves.py` | P6-P8: curve registry, matching rules, then-vs-now comparison, readiness labels |
| `src/bit/build.py` | Writes the dataset (`dataset/ideas.json`, CSVs) |
| `src/bit/site.py` | P11: generates the static site into `site/` |
| `src/bit/owners.py` | Patent owners (PatentsView assignees) and the "Patents big companies gave up" numbers |
| `config/curves.json` | The 9 trend curves, with sources |
| `config/site.json` | Site name, public address, contact link for "Report a mistake" |
| `config/picks.json` | The 30 hand-picked ideas on the home page and "They called it too early", each with a headline and a "today" note |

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

## Running the build

```bash
# P1-P2: lapsed patents in scope (~4 min)
.venv/bin/bit spike --maintfee data/raw/MaintFeeEvents_20261124.zip --cpc data/raw/g_cpc_current.tsv --run-id m1-first
# P3-P4: keyword pre-screen over full descriptions (one file per grant year)
.venv/bin/bit prescreen --run data/runs/m1-first --desc data/raw/g_detail_desc_text_1999.tsv.zip --desc data/raw/g_detail_desc_text_2013.tsv.zip
# P5: local model judges flagged sentences (needs Ollama running; ~2 s per sentence)
.venv/bin/bit judge --run data/runs/m1-first --titles data/raw/g_patent.tsv.zip
# P9: plain titles (~5 s per patent)
.venv/bin/bit plain --run data/runs/m1-first --abstracts data/raw/g_patent_abstract.tsv
# P6-P8: curves, scores, dataset
.venv/bin/bit owners --run data/runs/m1-first --assignees data/raw/g_assignee_disambiguated.tsv.zip
.venv/bin/bit build --run data/runs/m1-first --out dataset
# P11: static website
.venv/bin/bit site --dataset dataset --out site
python3 -m http.server 8000 --directory site   # then open http://localhost:8000
```

Every model step is cached, so re-running is fast. To add more grant years, download more `g_detail_desc_text_YYYY.tsv.zip` files and add `--desc` for each.

## Deploying

The site is hosted on Vercel, connected to this GitHub repo. Every push to `master` rebuilds it with the settings in `vercel.json`: Vercel runs `bit site` on the committed `dataset/` (plain Python, no packages to install) and publishes the `site/` folder. To change what the site shows, rebuild `dataset/` locally, commit it and push.

## Next

- Read the remaining grant years (1990-2022) for the full build
- Set `contact_url` in `config/site.json`, then choose a host and deploy `site/`
