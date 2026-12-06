# Before Its Time — Business Requirements Document

**Lapsed Patents v1** · Nov 26, 2026 (revised Nov 28, 2026 after engineering review) · Author: @Gem · Status: Draft, revised after EM review

> **Revision note:** Sections marked *(EM review)* were added or changed in the engineering review. The full list of changes and the reasons for them is in [Engineering review changes](#engineering-review-changes) at the end. A second revision the same day reshaped the website for a general audience; see [Website simplification changes](#website-simplification-changes). A third revision on Nov 29, 2026 made v1 a **one-time build** with no scheduled refresh; see [One-time build changes](#one-time-build-changes). A fourth revision the same day made the build **no-cost** (no paid AI calls) and fixed a strict definition of "held back"; see [No-cost build changes](#no-cost-build-changes). A fifth revision on Nov 30, 2026 **removed the accuracy checks**: the free local filter's result is published as is; see [Simplified build changes](#simplified-build-changes).

## Executive summary

Before Its Time is a free public website that surfaces US patents abandoned for non-payment of maintenance fees, and checks whether the constraints that held them back have since gone away. Example: an invention from 2003 that needed a battery or sensor too costly at the time, where public cost curves show that part is now far cheaper.

The site is static. All AI work runs offline in a batch pipeline with fully automated quality gates and no manual review of entries before publication. The underlying dataset is published openly on GitHub so others can reuse, cite and extend it.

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
2. Run the whole pipeline end to end with no human review of individual entries before publication. Quality comes from automated gates, calibrated once against a labeled golden set.
3. Publish the dataset openly (license per [Licensing](#licensing-em-review)) with a versioned, documented schema.
4. Produce at least one strong, shareable story a week for Nanobits.
5. Keep running costs close to zero: static hosting, batch LLM runs, no runtime AI.

**Non-goals for v1**

- No live chat, agent or on-demand AI analysis on the site.
- No legal or freedom-to-operate advice. The site never claims an invention is free to use.
- No claim that a revived idea *will* succeed. The site reports which constraints changed, not commercial viability.
- No non-US patents, papers, clinical trials or startup data. These are candidates for later versions.
- No user accounts.

## Target users and use cases

The site is written for the first two groups. The last two are served by the detail layer (see [Website requirements](#website-requirements-revised-nov-28-2026-simplified-for-a-general-audience)).

| User | What they want | Primary use case |
| --- | --- | --- |
| Curious readers (general public, Nanobits audience) | A good story in plain words | Read a featured idea and share it |
| Would-be builders (makers, hardware founders, small businesses) | Ideas whose blockers have cleared, and what to check before building | Search "what would you like to build?", filter by "Ready now", follow the "Before you build" checklist |
| Product managers | Patterns in why things fail | Browse by what held ideas back; read the summary stats in the detail layer |
| Researchers and students | A citable dataset | Download the dataset; cite a stable, versioned entry URL |

## Scope for v1

v1 covers US utility patents that expired for failure to pay maintenance fees, in a few hardware-heavy technology classes where constraints tend to be physical and measurable.

- **In scope:** US utility patents granted 1990 onward that lapsed for non-payment and were not later reinstated.
- **Not in v1:** patents that reached the end of their full term. *(Decided Nov 29, 2026; see open questions.)* Public copy still says "patent ended", so they can be added later without changing the site.
- **Starting technology classes (CPC), for engineering to confirm:** batteries and energy storage (H01M), solar and power generation (H02S, H02J), wireless and positioning (H04W, G01S), wearables and medical sensing devices (A61B), and computing hardware (G06F).
  - *(EM review)* A patent can carry many CPC codes. A patent is in scope if **any** of its CPC codes (inventive or additional) falls in an in-scope class; its **primary** class for filtering and stats is the first inventive CPC code. G06F and A61B are very large classes and may be narrowed to subgroups after the data spike's funnel counts (see M1).
- **Constraint types tracked:** cost of a component, energy and battery capacity, compute and processing, storage and memory, size and weight, and connectivity.
- **Constraint types recorded but not scored in v1:** market readiness, regulation and business model. They have no clean public curve to check against.
- **Launch target:** 100–300 published entries that pass every quality gate. This is a target, not a quota; the gates decide.

### What counts as "held back" *(decided Nov 29, 2026: strict definition)*

A patent qualifies only if its own text says that something about the technology available at the time (a part's cost, size or weight, power or battery, computing speed, memory or storage, bandwidth or range) **was a barrier to building, selling or using a product**, of a kind that better or cheaper technology could later remove.

It does **not** qualify when the text only:

- names a cost or burden the invention works around, avoids or schedules ("this step is computationally expensive, so it runs at night");
- describes a design choice, a fit between parts, or a plain property of a signal or component;
- picks a cheaper part instead ("an expensive chip; a cheaper part would do");
- states a general truth about a field ("video encoding is computationally intensive").

The site takes the patent at its word: the quote is the patent's own text, and the question is only whether the sentence *says* the technology held something back, not whether that was true. A broader reading (any stated cost or compute burden) was considered and rejected: it would multiply entries but weaken the stories and the site's promise.

## Data sources

Four free public sources cover v1. The USPTO maintenance fee file is the backbone; everything else enriches it.

| Source | Role in pipeline | Access | Notes |
| --- | --- | --- | --- |
| [USPTO Patent Maintenance Fee Events (1981–present)](https://data.uspto.gov/bulkdata/datasets/ptmnfee2) | Finds which patents lapsed and when ("time of death") | Bulk ASCII file, refreshed weekly; each file is cumulative | Public domain. Each record holds patent number, entity size, filing and grant dates, event date and event code. Engineering confirms the expiry and reinstatement codes against the data dictionary. |
| [PatentsView PatentSearch API](https://search.patentsview.org/docs/) | Title, abstract, CPC class, assignee, inventors, citations | REST API, free API key | Moved to the USPTO Open Data Portal in March 2026; the old API was retired in 2025. Check rate limits. *(EM review)* Prefer PatentsView bulk download tables over the API for full runs if rate limits make a full run take more than a few hours. |
| [Google Patents Public Datasets (BigQuery)](https://cloud.google.com/blog/products/gcp/google-patents-public-datasets-connecting-public-paid-and-private-patent-data) | Full description and claims text, where constraints are stated | SQL on BigQuery; first 1 TB a month free | Its GitHub examples repo was archived in April 2026. Confirm the tables are still refreshed. USPTO full-text bulk XML is the fallback. *(EM review)* Full-text tables are large: every query must select only needed columns and filter by a pre-computed list of publication numbers, and a dry-run byte estimate must be checked against the free-tier limit before the query runs. |
| [Our World in Data](https://ourworldindata.org/grapher/price-of-lithium-ion-battery-cells) | Constraint curves: battery cell price, solar module price, compute and storage cost | Per-chart CSV download | Battery cells fell from about $9,210/kWh in 1991 to about $78/kWh in 2024 (constant 2024 US$). Each curve needs a citation and refresh date. *(EM review)* Each OWID chart may carry the license of its upstream source; record the upstream source and license per curve (see [Licensing](#licensing-em-review)). |

**Known gap:** component-level curves (specific sensors, MEMS parts, displays) have no single clean public source. v1 only scores constraints that map to a curve in the registry, and flags the rest as "not checkable yet".

**Source text quality *(EM review)*:** pre-2001 full text is often OCR-derived and has hyphenation breaks, stray characters and inconsistent whitespace. P3 must record which text source and version each patent came from, and patents whose text fails a basic quality check (for example missing description, or a high ratio of non-dictionary tokens) are dropped at P3 with a logged reason rather than sent to the LLM.

## Automated pipeline — functional requirements

The pipeline runs **once**, offline, on a fixed snapshot of the source files taken before launch, and outputs the dataset plus a static site build. There is no scheduled refresh. Each stage writes its output to disk, so any stage can be re-run on its own while the build is being developed and tuned.

**Flow:** P1 Ingest → P2 Filter → P3 Enrich → P4 Pre-screen → P5 Extract (LLM) → P6 Map to curves → P7 Compare → P8 Score → P9 Write (LLM) → P10 Gate → P11 Publish. Build-level release gates (R1, R4) sit between P10 and P11.

Only the extract and write steps use an LLM to generate content; G3 and G7 also call an LLM as verifiers. Comparing against curves is plain code, and nothing reaches the site without passing every gate.

| ID | Stage | Requirement |
| --- | --- | --- |
| P1 | Ingest | Read the maintenance fee file in the source snapshot and record its checksum and file date. Select patents whose most recent event is expiry for non-payment, with no later reinstatement. The file is cumulative, so one file holds every event since 1981. |
| P2 | Filter | Keep only patents in the in-scope CPC classes and grant years. |
| P3 | Enrich | Fetch title, abstract, CPC class, assignee and citations (PatentsView), plus full description and claims (BigQuery). *(EM review)* Cache fetched text per patent with source and retrieval date; never re-fetch a patent already cached. Apply the text quality check above. |
| P4 | Pre-screen | Cheap keyword filter (no embeddings in v1) for constraint language ("cost-prohibitive", "power consumption", "battery life", "processing requirements"). Drop patents with no stated constraints. *(EM review)* Pre-screen recall is measured against the golden set; the target is that it drops no more than 10% of golden-set patents that do have stated constraints. |
| P5 | Extract | *(Revised Nov 30, 2026: one pass only. S1 decides; S2 is removed. See [Simplified build changes](#simplified-build-changes).)* *(Revised Nov 29, 2026: no paid AI.)* Two passes over the sentences P4 flagged, not the whole patent: **S1**, a small free local model (Llama 3.2 3B through Ollama, pinned by digest) keeps sentences that might state a limit, tuned to miss none; **S2**, a strict pass applying the definition above, by a larger free local model or by Claude in an interactive session (open question). Quotes are copied from the source, so they match by construction. *Original text:* An LLM pulls out a structured record: what the invention does, the problem it solves, and each stated constraint with its type, a verbatim quote and any number or unit given. *(EM review)* Uses a pinned model ID, temperature 0, schema-constrained structured output, and a versioned prompt. Patent text is treated as untrusted data, not instructions. Output is cached by (patent, text hash, model ID, prompt version). |
| P6 | Map to curves | Each constraint is matched to a curve in a fixed **constraint registry** (for example battery $/kWh, PV $/W, compute cost) or marked "not checkable yet". *(EM review)* The LLM may only choose from the closed list of registry curve IDs (or "none"); the choice is then checked by G4. |
| P7 | Compare | Deterministic code, not an LLM, compares the curve value in the **baseline year** with the **latest available value** and computes the change (for example a 20x drop). *(EM review)* Baseline year is the patent's earliest priority/filing year, not its grant year: the constraint was written when the application was drafted, and grant can be 2–5 years later. Both values must use the same unit and price basis (for example constant 2024 US$). Numbers quoted from the patent text are shown as quoted and are never compared directly to an inflation-adjusted curve. |
| P8 | Score | A **revival signal** from the share of checkable constraints that cleared their threshold, plus how much they moved. The formula is published. *(EM review)* "Cleared" is defined per curve in the registry (for example a 10x improvement in the curve's good direction), not one global number. The formula is versioned; a formula change re-scores every entry and is noted in the release changelog. |
| P9 | Write | *(Revised Nov 29, 2026.)* Idea pages are filled from fixed templates and record fields (title, abstract, quote, curve values). Any AI-assisted wording is done locally or in session, never through a paid API, and still passes G7's code checks and G8. *Original text:* An LLM writes the obituary text using only fields from the record. No new facts allowed. *(EM review)* Pinned model, versioned prompt, output cached like P5. |
| P10 | Gate | Run every quality gate (next section). Entries that fail are held out of the published set and logged with a reason. |
| P11 | Publish | Write the dataset (JSON + CSV), build the static site, and deploy. The release is tagged with the data version and the snapshot date. *(EM review)* Publish only runs if every build-level release gate (R1, R4) passes; otherwise nothing is published and the gate report says why. |

The constraint registry is the long-term asset. Adding one curve automatically rechecks every entry that depends on it.

### Constraint registry specification *(EM review)*

Each curve in the registry is a versioned file in the repository with these fields:

| Field | Example |
| --- | --- |
| `curve_id` | `battery_li_ion_cell_usd_per_kwh` |
| Description and constraint types it covers | Lithium-ion cell price; *cost of a component*, *energy and battery capacity* |
| Unit and price basis | US$/kWh, constant 2024 US$ |
| Good direction | down (cost) or up (for example energy density) |
| Clearing threshold | 10x change in the good direction |
| Data points | year → value, with years covered |
| Source, upstream source, license, URL, retrieval date | OWID; upstream source; license; link; date |
| Interpolation rule | linear between observed years if the gap is ≤ 3 years; never extrapolated |

Adding or changing a curve is a pull request that runs the golden-set evaluation (see [Testing](#testing-and-evaluation-em-review)).

### Run model, state and cost control *(EM review; revised Nov 29, 2026 for a one-time build)*

- **Where it runs:** on the maintainer's machine, started by hand, against the source snapshot. No scheduled job. A full build can take hours, so the pipeline must be resumable: each stage checkpoints to disk and a restart resumes from the last completed stage, not from the start.
- **State:** a run manifest records, per patent, the last stage completed and the inputs that produced each output (text hash, model ID, prompt version, registry version). A stage only re-runs for a patent when one of its inputs changed. This keeps re-runs cheap while rules and thresholds are being tuned before launch.
- **Storage:** raw source files, cached text and LLM outputs live outside the Git repository (local disk, backed up to low-cost object storage or a release asset). The release records the checksum and file date of every source file it used.
- **Budget cap behavior:** patents are processed in a fixed priority order (by pre-screen score). When the LLM budget cap is reached, the build stops sending new LLM calls and finishes gating what is already processed. Unprocessed patents are listed in the build report and are not published; a half-processed entry is never published.
- **Cost estimate:** before M2, the data spike produces a funnel (lapsed → in scope → with text → past pre-screen) and a measured cost per 1,000 patents through P5–P10, so the budget cap is set from data rather than a guess.
- **Source snapshot *(Nov 29, 2026)*:** `MaintFeeEvents_20261124.zip` (events up to Nov 23, 2026) and PatentsView `g_cpc_current` (file dated Feb 10, 2026). The site states the data date ("Patent data as of Nov 2026").

## Automated quality gates replacing manual review

No person checks individual entries before they publish, so every entry must pass all gates. A failure means the entry is held back, not fixed by hand. The design leans toward holding too much back rather than publishing something wrong.

| Gate | What it checks | How it's automated |
| --- | --- | --- |
| G1 Schema | Record is complete and well-formed | JSON schema validation |
| G2 Grounding | Every constraint quote really appears in the patent text | Substring match against the source text after a fixed, published normalization (Unicode NFKC, quote and dash folding, whitespace collapse, rejoining hyphenated line breaks). No fuzzy matching beyond that; any miss fails the entry. *(EM review: normalization added; exact match on raw OCR text would fail correct quotes.)* |
| G3 Independent verification | Extraction is correct and not overstated | *(Removed Nov 30, 2026.)* *(Revised Nov 29, 2026: replaced by S2 plus the owner's approval of the final shortlist.)* A second LLM pass re-reads the patent and accepts or rejects each constraint. *(EM review)* The verifier must be from a different model family than the extractor, so errors are less correlated, and it sees the patent text and the claimed constraint, not the extractor's reasoning. Rejection of any **scored** constraint fails the entry; a rejected unscored constraint is dropped from the record. |
| G4 Curve fit | The constraint really matches the curve it's mapped to | Registry match must clear a similarity threshold, and units must agree. *(EM review)* Units are compared after conversion through a fixed unit table (for example Wh ↔ kWh); unknown units fail. |
| G5 Numeric sanity | Comparisons are real | Code checks that curve data covers the baseline year and that the latest data point is no more than 3 years before the run date; no extrapolation. *(EM review: was "the current year", which would fail every entry because curves lag by one to two years.)* |
| G6 Lapse status | Patent was still lapsed on the snapshot date | Checked against the snapshot's maintenance fee file; reinstated patents are excluded. The site shows the data date, since a patent can be reinstated after it |
| G7 Writing faithfulness | The obituary adds no facts | *(Revised Nov 29, 2026: code checks only — every number and quote must match a record field; no AI judge.)* A judge pass checks every claim in the text against the record fields. *(EM review)* Every number in the obituary must also match a record field exactly (checked by code, not only by the judge). |
| G8 Claim language | No overclaiming | Banned phrases ("free to use", "will work", "guaranteed") cause a failure; the required disclaimer must be present. *(EM review)* The banned-phrase list is a versioned file; the disclaimer is inserted by the site template, not the LLM, and G8 checks it in the built page. |
| G9 Confidence floor | Overall confidence is high enough | *(Removed Nov 30, 2026: no golden set to set a threshold from.)* Publish only if combined confidence meets the threshold. *(EM review)* Combined confidence is computed from measurable signals (G3 agreement, G4 similarity scores, number of checkable constraints, text quality score), not from the LLM's own stated confidence, which is poorly calibrated. The formula and threshold are set on the golden set to hit a target precision (proposed: ≥ 95% of published entries correct on the held-out golden set). |

### Golden set *(EM review: changed from an open question to a requirement)*

> *Removed Nov 30, 2026.* No golden set is built and no accuracy is measured. The 40-patent pilot in `golden/pilot1.json` is kept only as a record. The text below is the earlier plan.

Thresholds for G3, G4, G9 and P4 cannot be set without labeled data, and prompt or model changes cannot be checked for regressions without it. v1 therefore requires a one-time golden set:

- *(Revised Nov 29, 2026.)* Drawn mostly from P4 hits, since real cases are only about 1% of in-scope patents, plus a random slice of non-hits to measure what P4 misses. Labeled by Claude in an interactive session against the strict definition; the owner reviews disagreements between Claude and the automated passes, and the final shortlist. Pilot of 40 patents in `golden/pilot1.json`.
- *Original text:* About 150 patents across the in-scope classes, labeled by the author: stated constraints with quotes, correct curve mapping, and whether the entry should publish.
- Split into a calibration half (to set thresholds) and a held-out half (to report precision and recall). The held-out half is never used for tuning.
- This is the only manual labeling step. It is done once for calibration, with a small top-up when a new class or curve is added, not per published entry.

### Build-level release gates *(EM review; R2 and R3 removed Nov 29, 2026)*

Per-entry gates can't catch a bad build (a prompt or rule regression, a damaged source file). These checks run over the whole release before P11 and block publish if any fails; the gate report says why.

| Gate | Blocks publish when |
| --- | --- |
| ~~R1 Golden-set precision~~ *(removed Nov 30, 2026)* | Precision on the held-out golden set falls below the target |
| R4 Source health | Any source file is missing, fails its recorded checksum, or has more than 0.1% unparseable lines |

R2 (pass-rate shift between runs) and R3 (churn between releases) were removed: both compared against a previous run, and there is only one. An override requires a commit to the build config that names the gate and the reason, so it shows in the release log.

**After publishing *(EM review: revised)*:** each page has a "Report an issue" link that opens a pre-filled GitHub issue using a fixed template. There is no later data run, so reports are handled by the maintainer:

- The maintainer triages reports weekly and labels each one valid or invalid. This is post-publication triage, not pre-publication review, and it is the only way to measure the "valid reported errors" metric. *(Needs product sign-off: this is a small recurring manual step.)*
- For a valid report, the maintainer sets the entry to **held** or **withdrawn** in a status file in the repository and rebuilds the site. This re-renders pages from the existing dataset; it does not pull new data or re-run the pipeline.
- **Report text is never fed to the LLM**: issue text is untrusted input and a prompt-injection path; it is shown to the maintainer, not the model.

**Monitoring without manual review:** the build publishes a gate report (pass rate per gate, reasons for failure, how much the two verification models agree, golden-set precision, release-gate results), linked from W7.

## Website requirements *(revised Nov 28, 2026: simplified for a general audience)*

The site is a static, read-only build generated from the dataset. It needs no server and no runtime AI.

**Who the site is for:** the main audience is the general public and people who might build on an idea, not patent specialists. The site is built in two layers:

- **Public layer (the default):** four pages in plain language. No patent jargon, class codes, gate names or scores in the main reading path.
- **Detail layer:** the full technical record, methodology, gate reports and dataset, one click away for researchers through "For researchers" and "the fine print" links. It is never in the main menu.

### Public layer

| ID | Page | Must have |
| --- | --- | --- |
| W1 | Home | A one-line promise ("Great inventions that came too early. Some may be ready now."), a search box framed as "What would you like to build?", 4–6 browse-by-area tiles, 3 featured ideas, "How it works" in three steps, and a "Before you build" prompt |
| W2 | Explore ideas | Card grid with in-browser search. Filters: **Area** (plain-language groups, see mapping below) and **How ready is it?** (readiness levels, see below). Each card shows the readiness level, a plain title, "Held back by: …" in one line, and the year first filed. A one-line explanation of each readiness level sits next to the filter. |
| W3 | Idea page | In this order: (1) readiness level, area and year; plain title and one-sentence description. (2) **The short version** panel: what held it back, what's changed, patent status, each in one line. (3) **Why it stalled**: a short plain story plus the inventor's own words as a verbatim quote, with the note that a stated limit is not proof of why the patent ended. (4) **What's changed since**: a simple then-vs-now visual for each checkable limit, with its source. Limits we can't check are listed in plain words ("We can't measure how sensor prices have changed yet"). (5) **Thinking of building it?**: the three-step checklist (look for related patents, see who's already doing it, get a freedom-to-operate check) and a link to the original patent. (6) **The fine print**, collapsed by default: patent number, owner on record, dates, a one-paragraph "how we checked", the versioned citation link, a link to the full technical record (W6), and "Spotted a mistake? Tell us". (7) 2–3 related ideas that share a limit. |
| W4 | How it works + Before you build | How a patent ends (renewal fees at about 3½, 7½ and 11½ years; all patents end after about 20 years). What we do, in three steps. **How we keep it accurate**: four plain promises (every quote is real, a second opinion, numbers from public data, you can flag mistakes). **What we don't tell you**: business success, the real reason it ended, legal freedom to build. **Before you build**: the full checklist. Suggest an idea / report a mistake. A "For researchers" section linking to the detail layer. |
| W5 | Every page | Header with three items only: Explore ideas, How it works, Before you build. Footer disclaimer in plain words: "Not legal advice. A patent that has ended may have related patents still in force. Check before you build." Footer links: Suggest an idea, Report a mistake, For researchers. |

### Detail layer (researchers)

| ID | Page | Must have |
| --- | --- | --- |
| W6 | Technical record per idea | Everything in the original entry spec: born/died dates, every constraint with type, quote, curve ID, baseline and latest values, change and cleared status, the revival score, gates passed, provenance (source snapshot, model IDs, prompt and registry versions), versioned citation URL. Linked from W3's fine print. |
| W7 | Methodology and data | Data sources and licenses, the pipeline, the gates and release gates, the scoring formula, the latest gate report, known limits, dataset download (JSON, CSV, schema, changelog). Includes the Constraint Clock charts (one per registry curve, with the ideas it unlocks marked at their threshold) and the summary stats (lapse timing, causes by class, constraints cleared), which were stand-alone pages in the first draft. |

### Plain-language mappings

The public layer shows labels; the dataset keeps the technical values. Both are generated from the same record, so they can't drift apart.

| Dataset value | Public label |
| --- | --- |
| Revival signal: top band | **Ready now**: what held it back has clearly changed |
| Revival signal: middle band | **Getting closer**: it has changed, but not by enough yet |
| No checkable constraint, or lowest band | **Too early to tell**: we can't measure it yet |
| H01M, H02S, H02J | Energy and home |
| A61B | Health and fitness |
| G06F | Gadgets and computers |
| H04W, G01S | Location and wireless |
| Lapsed for non-payment | "Patent ended" / "the owner stopped paying renewal fees" |
| Stated constraint | "What held it back" |

The score bands behind each readiness label are set from the published scoring formula (P8) and calibrated on the golden set.

### Generated plain-language text

The plain title, one-sentence description, "Held back by" line and "What's changed" line are written by P9 along with the story text. They are subject to the same gates as the obituary text (G7 faithfulness, G8 claim language), and G8's banned list adds builder-facing phrases such as "free to build", "safe to make" and "no patent". The "Before you build" checklist and the disclaimer are fixed template text, never generated.

Each idea has a stable URL based on its patent number, plus share images (Open Graph) generated automatically for social posts. Share images use the public-layer title, readiness label and the one-line "what's changed".

**Entry lifecycle and URL stability *(EM review)*:** researchers will cite entry URLs, so a URL must never 404 once published. Entries have a status of `published`, `held` (reported, under review) or `withdrawn` (confirmed wrong, or found to be reinstated). Held and withdrawn entries keep their URL as a short tombstone page that states the status, the date and the reason, with no obituary text. With one data release there is one version of each entry; if an entry is corrected, the page shows the correction date.

## Data model and versioning *(EM review)*

- **Schema:** the published record is defined by a JSON Schema in the repository. Minimum fields: patent number, title, CPC codes (primary and all), priority/filing, grant and lapse dates, status, constraints (type, verbatim quote, number and unit as stated, curve ID or "not checkable", baseline and latest values, change, cleared yes/no), revival signal, obituary text, gate results, and provenance (source snapshot IDs, model IDs, prompt versions, registry version, formula version).
- **Versioning:** the launch dataset is version 1.0.0. Corrections after launch (entries held or withdrawn from reports) are patch versions (1.0.1, …) with a changelog line each. No new entries are added after launch in v1.
- **Formats:** JSON is the canonical format; CSV is a flattened view (one row per entry, plus a separate constraints CSV) generated from it.

## Non-functional requirements

- **Cost *(revised Nov 29, 2026)*:** hosting under $5 a month, ideally free (GitHub Pages or Vercel). **No paid AI calls:** all AI runs on free local models on the maintainer's machine or in an interactive Claude session. The LLM budget cap in [Run model](#run-model-state-and-cost-control-em-review) does not apply.
- **Reproducibility *(EM review: reworded)*:** the build logs the source file versions, model IDs, prompt versions, registry and formula versions, and gate thresholds. LLM output is not guaranteed to be identical between calls, so the guarantee is: **given the cached LLM outputs and source snapshots for a release, rebuilding the dataset and site gives the same published set.** Everything after P5 and P9 is deterministic.
- **Model lifecycle *(EM review)*:** pinned model IDs will be retired by providers. Changing a model or prompt is a pull request that must pass the golden-set evaluation (R1) before it is used in a run, and the release changelog records it.
- **Refresh *(revised Nov 29, 2026)*:** none. v1 is built once from the source snapshot and curve data downloaded before launch. Every public page shows the data date.
- **Performance:** pages load in under 2 seconds on mobile; search works in the browser with 1,000+ entries. *(EM review)* Use a pre-built static search index rather than loading every entry's full text into the page; checked in CI with Lighthouse on a mid-range mobile profile.
- **Plain language:** public-layer pages aim for a reading level a general adult reader finds easy (around US grade 8). No patent jargon, class codes, gate names or numeric scores in the public layer. Checked by a readability score in CI on generated text and template copy.
- **Accessibility:** WCAG 2.1 AA; every chart has a text alternative. *(EM review)* Automated accessibility checks run in CI; they don't replace a manual keyboard and screen-reader pass before launch.
- **Openness:** code under an MIT license and data under the license chosen in [Licensing](#licensing-em-review), in a public GitHub repository.
- **Secrets:** API keys live only in local or CI environment variables and never appear in the repository or the site build. *(EM review)* Includes the BigQuery service account, scoped to read-only query access; the repository runs secret scanning.
- **Rollback *(EM review)*:** every site build is tagged; redeploying the previous tag restores the previous site in one command (for example if a correction rebuild goes wrong).

## Testing and evaluation *(EM review)*

- **Deterministic stages** (P1, P2, P6 unit handling, P7, P8, G1, G2, G4, G5, G6, G8) have unit tests with fixtures, including real maintenance fee records for each event code and OCR-damaged text for G2.
- **LLM stages** (P5, P9, G3, G7) are evaluated on the golden set; results are part of every model or prompt pull request.
- **End-to-end:** a small fixed sample (about 20 patents) runs through the whole pipeline in CI on every pull request, using cached LLM outputs so it is fast and free.
- **Site:** build, link check (no broken entry URLs between releases), Lighthouse and accessibility checks in CI.

## Licensing *(EM review)*

The output combines sources with different terms, so the dataset license follows the most restrictive one it includes:

- USPTO maintenance fee data and patent text: public domain (US government records).
- PatentsView, Google Patents Public Datasets and each OWID curve: confirm the license of each before M2 and record it in the registry. OWID's own charts are typically CC BY, but its upstream sources can have their own terms.
- **Proposal:** publish the dataset under **CC BY 4.0** rather than CC0, since the curve data likely requires attribution. The repository includes an attribution file listing every source.

## Success metrics

At 90 days after launch, success means the published data is trustworthy first, and widely used second.

| Metric | Target at 90 days | Why it matters |
| --- | --- | --- |
| Valid reported errors per 100 published entries | Under 2 | The main stand-in for accuracy when nobody reviews entries before they publish. Validity is set by weekly maintainer triage. |
| ~~Held-out golden-set precision~~ *(removed Nov 30, 2026)* | ≥ 95% | A direct accuracy measure that doesn't depend on readers reporting errors |
| Published entries | 100–300 | Enough to browse and run stats on |
| Agreement between the two verification models (G3) | Tracked and published; target set after the first run | Early warning of extraction drift |
| Monthly unique visitors | Set after the first month | Measures reach |
| Dataset downloads, forks and citations | At least 1 external reuse | Shows it works as a public good |
| Nanobits issues built on an entry | 1 a week | The content engine |

## Risks, legal and ethical considerations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| A wrong entry goes viral | Damages the project's credibility | Gates G2/G3/G7 plus a calibrated confidence floor; reported entries auto-held; methodology page states the limits |
| Readers treat "lapsed" as "free to build" | Legal exposure for readers | Disclaimer on every page; fixed "Before you build" checklist on every idea page; G8 bans overclaiming, including builder-facing phrases; related patents (continuations, other countries) flagged where known |
| Plain-language summaries oversimplify | Readers take away a claim the record doesn't support | Summary lines are generated from record fields and pass G7 and G8; readiness labels map one-to-one to published score bands; the fine print and technical record are one click away |
| Patent is reinstated after the snapshot date | Entry becomes inaccurate | Pages show the data date; the disclaimer and "Before you build" checklist tell readers to check status; a reported reinstatement is withdrawn as a tombstone, URL kept |
| Constraint stated in the patent isn't the real reason it lapsed | Misleading cause of death | Label it "stated constraint", never "reason it died"; most lapses are business decisions, and the copy says so |
| A source file is damaged or misread | Wrong or missing entries | Source files kept with checksums; R4 blocks publish on a bad source |
| LLM costs balloon | Budget overrun | *(Resolved Nov 29, 2026: no paid AI calls.)* Local models only; caching so re-runs cost no time |
| Small local model is unreliable *(Nov 29, 2026)* | Wrong entries, or real ones missed | **Accepted Nov 30, 2026.** S1's result is published as is. From the pilot, expect about 1 in 3 published entries to meet the strict definition; the rest show a real complaint in the patent that is weaker than a true barrier |
| Naming inventors or assignees | Unwanted attention for individuals | Show the names exactly as on the public record, with no commentary on them; obituary text never blames people |
| Report link used to take down entries in bulk *(EM review)* | Good entries disappear | Reports never hold an entry automatically; the maintainer decides |
| Prompt injection via patent text or issue text *(EM review)* | Model output is steered | Patent text passed as data with schema-constrained output and grounding gates; issue text never reaches the model |
| Prompt or model change silently lowers quality *(EM review)* | Many wrong entries at once | Golden-set evaluation on every change; release gate R1 |
| Curves mix price bases or units *(EM review)* | Wrong "then vs now" numbers | Registry records unit and price basis; G4 unit check; patent numbers never compared directly to adjusted curves |

USPTO maintenance fee data carries a public domain mark. Patent text is a public government record.

## Milestones

Each phase ends with a gate; dates to be set after the engineering review.

1. **Data spike.** Load the maintenance fee file, confirm event codes, count lapsed patents per in-scope class. *Exit: counts per class, the full text pulled for a sample of 100 patents, the funnel and cost-per-1,000 estimate, source licenses confirmed, and the golden set labeled (about 150 patents).* *(EM review: golden set, funnel and licensing moved here because M2 thresholds depend on them.)*
2. **Pipeline MVP (P1–P8).** Run end to end on one class (batteries, H01M) with 2–3 registry curves, with caching, the run manifest and resumable stages. *Exit: records that pass G1–G6, and golden-set precision and recall reported for P4 and P5.*
3. **Gates and writing (P9–P10).** Add G7–G9, release gates R1 and R4 and the gate report. *Exit: pass rate, model-agreement and held-out golden-set precision published, with G9 threshold set from the calibration half.*
4. **Website v1.** Public layer (W1–W5) and detail layer (W6–W7) built from the dataset, including tombstone pages and versioned entry URLs. *Exit: the site deploys from one command, redeploying the previous tag rolls it back, and 5 people from outside the project can explain what one idea page says and what to check before building, without help. The same test checks the readiness and area names: each reader sorts sample ideas by the labels alone and says what each label means. Any label that 2 or more readers misread is renamed and retested before M5.*
5. **Expand and launch.** All in-scope classes, registry grown to about 8 curves, public launch alongside a Nanobits issue. *Exit: 100+ published entries, held-out precision at or above target, and release gates R1 and R4 passing on the final build.*

## Open questions for engineering review

- [ ] Which maintenance fee event codes mean expiry for non-payment, and which mean reinstatement? Confirm against the USPTO data dictionary. *(Answered in M1.)*
- [ ] Are the Google Patents BigQuery tables still refreshed after the examples repo was archived in April 2026? If not, is USPTO full-text bulk XML the replacement?
- [ ] What are PatentsView PatentSearch API rate limits, and can a full run stay within them, or should we use bulk downloads? *(Default: bulk downloads if a full run would take more than a few hours.)*
- [x] ~~Which two models do G3 independent verification?~~ **Superseded Nov 29, 2026:** no paid AI; G3 is replaced by S2 and the owner's shortlist approval. The G9 threshold is set from the golden set.
- [x] **Resolved Nov 30, 2026: no S2.** ~~*(New, Nov 29, 2026)* Who runs S2, the strict pass: a larger free local model (for example a 7–8B model, ~4.7 GB download, about 3× slower) or Claude in an interactive session (no API cost, uses the Claude plan)? Decide from S1's pass count on all candidates.~~
- [ ] Is there a public source for sensor and component price curves, or do we hold that constraint type back from v1?
- [x] ~~Should we build a one-time "golden set" of labeled entries to calibrate the gates?~~ **Resolved: yes, required.** See [Golden set](#golden-set-em-review-changed-from-an-open-question-to-a-requirement).
- [ ] Static site stack: Astro, Next.js static export, or plain HTML generated by a script? *(EM recommendation: Astro or a plain generator script; the site is content-only, and either produces pure static output with a built-in path to a static search index. Next.js static export adds weight for no v1 benefit.)*
- [ ] How do we detect related patents (continuations, family members in other countries) that are still in force, to strengthen the disclaimer?
- [ ] *(New)* Product sign-off on weekly maintainer triage of issue reports, the one recurring manual step.
- [ ] *(New)* Dataset license: CC BY 4.0 (proposed) or CC0 if every included source allows it?
- [ ] *(New)* Where do run artifacts live (object storage bucket vs GitHub release assets), and what is the retention period for source snapshots?
- [ ] *(New)* Should G06F and A61B be narrowed to subgroups? Decide from M1 funnel counts.
- [x] ~~*(New, product)* Should scope widen from patents that ended for unpaid fees to **all ended patents**, including those that reached the end of their full term?~~ **Resolved Nov 29, 2026: not in v1.** Full-term expiry is not an event in the maintenance fee file. The end date would have to be calculated from filing date, term adjustments, extensions and terminal disclaimers, which needs a new pipeline stage and a new gate. Revisit after launch. The public copy already says "patent ended", so the site won't need to change.
- [x] ~~*(New, product)* Final names for the readiness levels and the area groups.~~ **Resolved Nov 29, 2026: test with readers before launch.** The current names ("Ready now", "Getting closer", "Too early to tell", and the four areas) are working names. They are tested as part of the M4 reader test, and the names are locked before M5. Because the display labels come from one fixed mapping (see [Plain-language mappings](#plain-language-mappings)), renaming them changes copy only, not data.

## Engineering review changes

Summary of what the EM review changed and why.

| # | Gap in the draft | Change |
| --- | --- | --- |
| 1 | G5 required curve data for "the current year"; public curves lag by 1–2 years, so every entry would fail | G5 accepts the latest data point if it is within 3 years of the run date |
| 2 | P7 compared against the grant year; constraints are written at filing, often years earlier | Baseline year is the earliest priority/filing year |
| 3 | No rule for units or price basis (nominal vs constant dollars) | Registry records unit and basis; unit table in G4; patent numbers never compared directly to adjusted curves |
| 4 | G2 exact match would fail correct quotes from OCR-damaged older text | Fixed, published normalization before matching; text quality check at P3 |
| 5 | "Same inputs give the same published set" isn't true for LLM calls | Reproducibility defined over cached LLM outputs and source snapshots |
| 6 | No run model: no caching, state, storage, resumability or behavior at the budget cap | New "Run model, state and cost control" section |
| 7 | G9 "combined confidence" undefined; no data to set any threshold | Confidence computed from measurable signals; golden set made a requirement |
| 8 | G3 verifier could share the extractor's blind spots; "disagreement" undefined | Different model family; per-constraint rule for scored vs unscored |
| 9 | Only per-entry gates; a bad run could publish many bad entries that each pass | Run-level release gates R1–R4; pass-rate warning made enforceable |
| 10 | Report flow let anyone unpublish anything, and fed issue text to the LLM | Per-run cap on auto-holds; issue text never reaches the model; weekly triage |
| 11 | "Valid reported errors" had no one to decide validity | Weekly maintainer triage, flagged for product sign-off; golden-set precision added as a direct metric |
| 12 | Unpublishing would break cited URLs | Entry statuses, tombstone pages and versioned entry URLs |
| 13 | No dataset schema or versioning rules | New "Data model and versioning" section |
| 14 | CC0 may conflict with attribution-licensed curve data | Per-source license check; CC BY 4.0 proposed |
| 15 | No testing strategy, and no guard against model retirement or prompt regressions | New "Testing and evaluation" section; model lifecycle requirement |
| 16 | No rollback or alerting | Tagged releases with one-command rollback; alerts on failed or blocked runs |
| 17 | Constraint registry had no spec | Registry fields, per-curve clearing threshold and direction, interpolation rule |
| 18 | Broken pipeline-flow embed in the exported document | Replaced with a text flow line |

## Website simplification changes

Second revision, Nov 28, 2026, after reviewing the first website prototype: it read as too technical for the general public and for people looking for ideas to build.

| # | What was too technical | Change |
| --- | --- | --- |
| 1 | Eight pages, three of them stats and methodology, all in the main menu | Two layers: a four-page public layer (W1–W5) and a detail layer for researchers (W6–W7) that is never in the main menu |
| 2 | Jargon: "lapsed", "cause of death", "revival signal", CPC codes, gate names | Plain labels with a fixed mapping to the dataset values |
| 3 | Browsing started from technology classes | Search framed as "What would you like to build?" and browse by everyday areas |
| 4 | The entry page led with tables and provenance | The idea page leads with a three-line short version, then story, quote, simple then-vs-now, and a "Thinking of building it?" checklist; technical detail goes in a collapsed "fine print" section |
| 5 | Nothing told would-be builders what to do next | A fixed "Before you build" checklist on every idea page and a full guide on W4 |
| 6 | No requirement for readable copy | Plain-language requirement with a readability check in CI |
| 7 | Constraint Clock and "Why ideas die" were stand-alone pages | Folded into the detail layer (W7); their headline numbers appear inside each idea |
| 8 | Audience mix unclear | Target users reordered: curious readers and would-be builders first |
| 9 | Scope said only "lapsed for non-payment" | Open question added on widening to all ended patents, with the engineering cost. *Decided Nov 29: not in v1.* |
| 10 | Label names were untested guesses | Working names tested in the M4 reader test and locked before M5 *(decided Nov 29)* |

## One-time build changes

Third revision, Nov 29, 2026: v1 is built once, from the latest data available before launch, with no scheduled refresh.

| # | Was | Now |
| --- | --- | --- |
| 1 | Monthly scheduled pipeline run | One build by hand from a fixed source snapshot (fee file of Nov 24, 2026; CPC table of Feb 10, 2026) |
| 2 | P1 diffed each run against the previous one | P1 reads the snapshot once; no diff |
| 3 | G6 rechecked lapse status every run | G6 checks once against the snapshot; pages show the data date |
| 4 | Release gates R2 (pass-rate shift) and R3 (churn) compared runs | Removed; R1 and R4 kept |
| 5 | Reports auto-held entries on the next run | The maintainer holds or withdraws entries by hand and rebuilds the site from the same data |
| 6 | Semantic versioning across releases; versioned entry URLs | Dataset 1.0.0 at launch, patch versions for corrections only; one URL per entry |
| 7 | Budget cap carried leftover patents to the next run | Leftover patents are listed and not published |
| 8 | M5 exit needed one monthly re-run | M5 exit needs R1 and R4 passing on the final build |
| 9 | Where AI may run was implicit | Confirmed: AI (P5, P9, G3, G7) runs only inside the one-time build. The website makes no AI calls. |

## No-cost build changes

Fourth revision, Nov 29, 2026: the build makes no paid AI calls, and "held back" has a strict definition (see [What counts as "held back"](#what-counts-as-held-back-decided-nov-29-2026-strict-definition)).

| # | Was | Now |
| --- | --- | --- |
| 1 | P5: a paid LLM reads each whole patent | S1: a free local model (Llama 3.2 3B via Ollama) screens only the P4 sentences; S2: a strict pass by a larger free local model or Claude in session (open question) |
| 2 | G3: a second paid model from another family | Replaced by S2 plus the owner's approval of the final shortlist |
| 3 | P9: a paid LLM writes each story | Templates from record fields; any AI wording done locally or in session |
| 4 | G7: an AI judge plus number checks | Code checks only |
| 5 | Golden set labeled entirely by the author | Labeled by Claude in session; the owner reviews disagreements and the shortlist |
| 6 | LLM budget cap and cost per 1,000 patents | Not needed; the measure is run time (pilot: about 2.4 s per sentence on an 8 GB Mac) |
| 7 | "Held back" undefined; a broad reading was possible | Strict definition: the text must say the technology was a barrier to a product |
| 8 | No-manual-review principle | Relaxed at one point: the owner approves the final shortlist (100–300 entries), not individual sentences |

**Pilot results (40 patents, 65 sentences, strict labels):** S1 with prompt v1 caught 10 of 11 real limits at 24% precision; with prompt v2, 11 of 11 at 35% precision.

## Simplified build changes

Fifth revision, Nov 30, 2026: the owner decided the extra checking costs more time than it is worth. The free local filter (S1) decides what is published.

| # | Was | Now |
| --- | --- | --- |
| 1 | S2: a strict second pass over S1's results | Removed |
| 2 | Owner approves the final shortlist | Removed; no manual review step at all |
| 3 | Golden set of about 150 labeled patents; R1 precision gate; ≥ 95% precision target | Removed; the 40-patent pilot is kept as a record only |
| 4 | G3 verification and G9 confidence floor | Removed |
| 5 | Strict definition enforced by S2 | The definition stays in S1's prompt; it is not checked afterwards |

Automatic code checks that take no one's time stay: source file checksums (R4), quotes copied from the patent text (G2), and the unit tests.

**First full run (Nov 30, 2026):** 1,807 keyword candidates from 1999 and 2013; S1 kept 1,090 (1,429 of 2,801 sentences said yes), in 89 minutes on an 8 GB Mac.

**Build status (Nov 30, 2026):** P6-P11 are built. 9 trend curves in `config/curves.json` (6 from Our World in Data or hand-entered from cited papers, marked approximate where so); keyword rules match each limit to a curve; readiness uses the filing year as baseline, ≥ 10× for Ready now and ≥ 2× for Getting closer. Plain titles come from the same free local model. The static site (W1-W7) is generated by `bit site`. Owner on record is not shown, since the assignee table isn't in the snapshot. "Report a mistake" shows a holding message until a contact link is set in `config/site.json`.
