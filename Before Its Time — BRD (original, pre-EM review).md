# Before Its Time — Business Requirements Document

**Lapsed Patents v1** · Nov 26, 2026 · Author: @Gem · Status: Draft for engineering review

## Executive summary

Before Its Time is a free public website that surfaces US patents abandoned for non-payment of maintenance fees, and checks whether the constraints that held them back have since gone away. Example: an invention from 2003 that needed a battery or sensor too costly at the time, where public cost curves show that part is now far cheaper.

The site is static. All AI work runs offline in a batch pipeline with fully automated quality gates and no manual review of entries. The underlying dataset is published openly on GitHub so others can reuse, cite and extend it.

The v1 bet: a small, high-confidence set of entries, each one traceable to its source text, beats a large set of plausible-sounding guesses.

## Problem and opportunity

Successful inventions are well documented. Abandoned ones vanish, even when the reason they failed was temporary, such as a component that cost too much, too little compute, or batteries that couldn't last.

- **The signal exists but is buried.** USPTO records every patent that lapses for unpaid maintenance fees. It does not record *why* it lapsed or whether that reason still applies.
- **The constraints are often written down.** Patent descriptions regularly describe their own limits (cost, power, size, processing).
- **The world has changed measurably.** Public datasets track how the cost and performance of key enablers (batteries, solar, compute, storage) have moved over decades.
- **Nobody connects the three.** No public tool links a lapsed invention's stated constraints to today's cost curves.

The opportunity is to join these sources and publish the results as a browsable, citable public resource.

## Goals and non-goals

**Goals**

1. Publish a public website of lapsed US patents, each tied to its stated constraints and to evidence on whether those constraints have changed.
2. Run the whole pipeline end to end with no human review of individual entries. Quality comes from automated gates.
3. Publish the dataset openly (CC0 or CC-BY) with a versioned, documented schema.
4. Produce at least one strong, shareable story a week for Nanobits.
5. Keep running costs close to zero: static hosting, batch LLM runs, no runtime AI.

**Non-goals for v1**

- No live chat, agent or on-demand AI analysis on the site.
- No legal or freedom-to-operate advice. The site never claims an invention is free to use.
- No claim that a revived idea *will* succeed. The site reports which constraints changed, not commercial viability.
- No non-US patents, papers, clinical trials or startup data. These are candidates for later versions.
- No user accounts.

## Target users and use cases

| User | What they want | Primary use case |
| --- | --- | --- |
| Hardware founders and inventors | Product ideas whose blockers have cleared | Filter by "constraint cleared" in their domain |
| Product managers | Patterns in why things fail | Browse by cause of death; read the stats page |
| Researchers and students | A citable dataset | Download the dataset; cite a stable entry URL |
| Curious readers (Nanobits audience) | A good story | Read a featured "obituary" and share it |

## Scope for v1

v1 covers US utility patents that expired for failure to pay maintenance fees, in a few hardware-heavy technology classes where constraints tend to be physical and measurable.

- **In scope:** US utility patents granted 1990 onward that lapsed for non-payment and were not later reinstated.
- **Starting technology classes (CPC), for engineering to confirm:** batteries and energy storage (H01M), solar and power generation (H02S, H02J), wireless and positioning (H04W, G01S), wearables and medical sensing devices (A61B), and computing hardware (G06F).
- **Constraint types tracked:** cost of a component, energy and battery capacity, compute and processing, storage and memory, size and weight, and connectivity.
- **Constraint types recorded but not scored in v1:** market readiness, regulation and business model. They have no clean public curve to check against.
- **Launch target:** 100–300 published entries that pass every quality gate. This is a target, not a quota; the gates decide.

## Data sources

Four free public sources cover v1. The USPTO maintenance fee file is the backbone; everything else enriches it.

| Source | Role in pipeline | Access | Notes |
| --- | --- | --- | --- |
| [USPTO Patent Maintenance Fee Events (1981–present)](https://data.uspto.gov/bulkdata/datasets/ptmnfee2) | Finds which patents lapsed and when ("time of death") | Bulk ASCII file, refreshed weekly; each file is cumulative | Public domain. Each record holds patent number, entity size, filing and grant dates, event date and event code. Engineering confirms the expiry and reinstatement codes against the data dictionary. |
| [PatentsView PatentSearch API](https://search.patentsview.org/docs/) | Title, abstract, CPC class, assignee, inventors, citations | REST API, free API key | Moved to the USPTO Open Data Portal in March 2026; the old API was retired in 2025. Check rate limits. |
| [Google Patents Public Datasets (BigQuery)](https://cloud.google.com/blog/products/gcp/google-patents-public-datasets-connecting-public-paid-and-private-patent-data) | Full description and claims text, where constraints are stated | SQL on BigQuery; first 1 TB a month free | Its GitHub examples repo was archived in April 2026. Confirm the tables are still refreshed. USPTO full-text bulk XML is the fallback. |
| [Our World in Data](https://ourworldindata.org/grapher/price-of-lithium-ion-battery-cells) | Constraint curves: battery cell price, solar module price, compute and storage cost | Per-chart CSV download | Battery cells fell from about $9,210/kWh in 1991 to about $78/kWh in 2024 (constant 2024 US$). Each curve needs a citation and refresh date. |

**Known gap:** component-level curves (specific sensors, MEMS parts, displays) have no single clean public source. v1 only scores constraints that map to a curve in the registry, and flags the rest as "not checkable yet".

## Automated pipeline — functional requirements

The pipeline runs offline as a scheduled batch job and outputs a versioned dataset plus a static site build. Each stage writes its output to disk, so any stage can be re-run on its own.

&#91;embedded content: pipeline flow · 11 stages, one gate\]

Only the extract and write steps use an LLM to generate content; comparing against curves is plain code, and nothing reaches the site without passing every gate.

| ID | Stage | Requirement |
| --- | --- | --- |
| P1 | Ingest | Download the latest maintenance fee file. Select patents whose most recent event is expiry for non-payment, with no later reinstatement. |
| P2 | Filter | Keep only patents in the in-scope CPC classes and grant years. |
| P3 | Enrich | Fetch title, abstract, CPC class, assignee and citations (PatentsView), plus full description and claims (BigQuery). |
| P4 | Pre-screen | Cheap keyword and embedding filter for constraint language ("cost-prohibitive", "power consumption", "battery life", "processing requirements"). Drop patents with no stated constraints. |
| P5 | Extract | An LLM pulls out a structured record: what the invention does, the problem it solves, and each stated constraint with its type, a verbatim quote and any number or unit given. |
| P6 | Map to curves | Each constraint is matched to a curve in a fixed **constraint registry** (for example battery $/kWh, PV $/W, compute cost) or marked "not checkable yet". |
| P7 | Compare | Deterministic code, not an LLM, compares the curve value in the grant year with the latest value and computes the change (for example a 20x drop). |
| P8 | Score | A **revival signal** from the share of checkable constraints that cleared a set threshold, plus how much they moved. The formula is published. |
| P9 | Write | An LLM writes the obituary text using only fields from the record. No new facts allowed. |
| P10 | Gate | Run every quality gate (next section). Entries that fail are held out of the published set and logged with a reason. |
| P11 | Publish | Write the dataset (JSON + CSV), build the static site, and deploy. Each release is tagged with the data version and run date. |

The constraint registry is the long-term asset. Adding one curve automatically rechecks every entry that depends on it.

## Automated quality gates replacing manual review

No person checks individual entries, so every entry must pass all gates before it is published. A failure means the entry is held back, not fixed by hand. The design leans toward holding too much back rather than publishing something wrong.

| Gate | What it checks | How it's automated |
| --- | --- | --- |
| G1 Schema | Record is complete and well-formed | JSON schema validation |
| G2 Grounding | Every constraint quote really appears in the patent text | Exact substring match against the source text; any miss fails the entry |
| G3 Independent verification | Extraction is correct and not overstated | A second LLM pass (different model or prompt) re-reads the patent and accepts or rejects each constraint; disagreement fails the entry |
| G4 Curve fit | The constraint really matches the curve it's mapped to | Registry match must clear a similarity threshold, and units must agree |
| G5 Numeric sanity | Comparisons are real | Code checks that curve data covers both the grant year and the current year; no extrapolation |
| G6 Lapse status | Patent is still lapsed | Recheck the latest maintenance fee file on every run; reinstated patents are removed |
| G7 Writing faithfulness | The obituary adds no facts | A judge pass checks every claim in the text against the record fields |
| G8 Claim language | No overclaiming | Banned phrases ("free to use", "will work", "guaranteed") cause a failure; the required disclaimer must be present |
| G9 Confidence floor | Overall confidence is high enough | Publish only if combined confidence meets the threshold |

**After publishing:** each page has a "Report an issue" link that opens a GitHub issue. Reported entries are automatically unpublished on the next run until the pipeline re-runs them with the report as extra context.

**Monitoring without manual review:** each run publishes a gate report (pass rate per gate, reasons for failure, how much the two verification models agree). A sudden jump in pass rate is treated as a warning sign, not a win.

## Website requirements

The site is a static, read-only build generated from the dataset. It needs no server and no runtime AI.

| ID | Page | Must have |
| --- | --- | --- |
| W1 | Home | The thesis in one line, a featured entry, top-line stats, and a link to download the dataset |
| W2 | The Graveyard | Card grid. Filters: technology class, cause of death, revival signal, lapse year. Text search across all entries, done in the browser. |
| W3 | Entry page (obituary) | Born (filed/granted), died (lapse date), what it tried to do, cause of death, a then-vs-now table of constraints with a quote and a curve citation for each, the revival signal, and links to the patent on USPTO and Google Patents |
| W4 | Constraint Clock | One chart per registry curve, with the entries it unlocks marked at their threshold |
| W5 | Why ideas die | Summary stats: lapse timing (at 4, 8 or 12 years), causes by technology class, and constraints cleared |
| W6 | Methodology | Data sources, the pipeline, the gates, the scoring formula, the latest gate report, known limits |
| W7 | Nominate / report | Links that open pre-filled GitHub issues |
| W8 | Every page | Disclaimer: "Not legal advice. A lapsed patent may have related patents still in force. Check freedom to operate before building." |

Each entry has a stable URL based on its patent number, plus share images (Open Graph) generated automatically for social posts.

## Non-functional requirements

- **Cost:** hosting under $5 a month, ideally free (GitHub Pages or Vercel). Each full pipeline run has an LLM budget cap set in config; the run stops when it's reached.
- **Reproducibility:** every run logs the source file versions, model IDs, prompt versions and gate thresholds. The same inputs give the same published set.
- **Refresh:** re-run monthly. G6 (lapse status) and curve refreshes run on every run.
- **Performance:** pages load in under 2 seconds on mobile; search works in the browser with 1,000+ entries.
- **Accessibility:** WCAG 2.1 AA; every chart has a text alternative.
- **Openness:** code under an MIT license and data under CC0 or CC-BY, in a public GitHub repository.
- **Secrets:** API keys live only in local or CI environment variables and never appear in the repository or the site build.

## Success metrics

At 90 days after launch, success means the published data is trustworthy first, and widely used second.

| Metric | Target at 90 days | Why it matters |
| --- | --- | --- |
| Valid reported errors per 100 published entries | Under 2 | The main stand-in for accuracy when nobody reviews entries |
| Published entries | 100–300 | Enough to browse and run stats on |
| Agreement between the two verification models (G3) | Tracked and published; target set after the first run | Early warning of extraction drift |
| Monthly unique visitors | Set after the first month | Measures reach |
| Dataset downloads, forks and citations | At least 1 external reuse | Shows it works as a public good |
| Nanobits issues built on an entry | 1 a week | The content engine |

## Risks, legal and ethical considerations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| A wrong entry goes viral | Damages the project's credibility | Gates G2/G3/G7 plus a high confidence floor; reported entries auto-unpublished; methodology page states the limits |
| Readers treat "lapsed" as "free to build" | Legal exposure for readers | Disclaimer on every page; G8 bans overclaiming; related patents (continuations, other countries) flagged where known |
| Patent is reinstated after publishing | Entry becomes inaccurate | G6 rechecks lapse status on every run |
| Constraint stated in the patent isn't the real reason it lapsed | Misleading cause of death | Label it "stated constraint", never "reason it died"; most lapses are business decisions, and the copy says so |
| A data source changes or disappears | Pipeline breaks | Fallback sources listed; source files cached for each release |
| LLM costs balloon | Budget overrun | Cheap pre-screen (P4) before any LLM call; per-run budget cap |
| Naming inventors or assignees | Unwanted attention for individuals | Show the names exactly as on the public record, with no commentary on them; obituary text never blames people |

USPTO maintenance fee data carries a public domain mark. Patent text is a public government record.

## Milestones

Each phase ends with a gate; dates to be set after the engineering review.

1. **Data spike.** Load the maintenance fee file, confirm event codes, count lapsed patents per in-scope class. *Exit: counts per class, plus the full text pulled for a sample of 100 patents.*
2. **Pipeline MVP (P1–P8).** Run end to end on one class (batteries, H01M) with 2–3 registry curves. *Exit: records that pass G1–G6.*
3. **Gates and writing (P9–P10).** Add G7–G9 and the gate report. *Exit: pass rate and model-agreement numbers published.*
4. **Website v1.** Pages W1–W8 built from the dataset. *Exit: the site deploys from one command.*
5. **Expand and launch.** All in-scope classes, registry grown to about 8 curves, public launch alongside a Nanobits issue. *Exit: 100+ published entries.*

## Open questions for engineering review

- [ ] Which maintenance fee event codes mean expiry for non-payment, and which mean reinstatement? Confirm against the USPTO data dictionary.
- [ ] Are the Google Patents BigQuery tables still refreshed after the examples repo was archived in April 2026? If not, is USPTO full-text bulk XML the replacement?
- [ ] What are PatentsView PatentSearch API rate limits, and can a full run stay within them, or should we use bulk downloads?
- [ ] Which two models do G3 independent verification, and what confidence threshold do we use for G9?
- [ ] Is there a public source for sensor and component price curves, or do we hold that constraint type back from v1?
- [ ] Should we build a one-time "golden set" of labeled entries to calibrate the gates? This would be the only manual step, done once for calibration rather than for each entry.
- [ ] Static site stack: Astro, Next.js static export, or plain HTML generated by a script?
- [ ] How do we detect related patents (continuations, family members in other countries) that are still in force, to strengthen the disclaimer?

## Sources

- [USPTO Patent Maintenance Fee Events dataset (data.gov)](https://catalog.data.gov/dataset/patent-grant-maintenance-fee-events-september-1-1981-present-7d26f)
- [USPTO notice: PatentsView migrating to the Open Data Portal](https://www.uspto.gov/subscription-center/2026/patentsview-migrating-uspto-open-data-portal-march-20)
- [google/patents-public-data (GitHub, archived)](https://github.com/google/patents-public-data)
- [Our World in Data: battery price update](https://ourworldindata.org/battery-prices-have-fallen-more-than-99-in-the-last-three-decades)
