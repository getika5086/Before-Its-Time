"""Command line: `bit codes`, `bit spike`, `bit prescreen`, `bit sample`, `bit judge`.

    bit codes MAINTFEE_FILE
        List every event code in the file with its count and configured role.

    bit spike --maintfee FILE [--cpc FILE] [--data-dir data]
        Run the M1 data spike: record source checksums, find lapsed patents,
        apply v1 scope, and write the funnel to data/runs/<run-id>/.

    bit prescreen --run RUN_DIR (--abstracts FILE | --desc FILE [--desc ...])
        Keyword pre-screen (P4) over every in-scope patent's abstract, or over
        every in-scope patent found in the given description files.

    bit sample --run RUN_DIR --desc g_detail_desc_text_YYYY.zip [--desc ...]
               [--titles g_patent.tsv.zip] [--abstracts g_patent_abstract.tsv.zip] [--n 100]
        Draw the full-text sample, balanced across classes; check text quality
        and pre-screen each description. Writes RUN_DIR/sample/.

    bit judge --run RUN_DIR --titles g_patent.tsv.zip [--n N] [--seed S] [--workers W]
        Ask the local model (Ollama, config/judge.json) which pre-screen sentences
        are real "held back" limits. --n judges a year-balanced random subset.
        Writes RUN_DIR/judge/.

v1 is a one-time build from a fixed source snapshot (BRD: One-time build
changes), so there is no download command and no diff between runs.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import load_event_codes, load_scope
from .cpc import load_cpc, open_cpc
from .funnel import build_funnel, code_table, funnel_dict, funnel_markdown
from .maintfee import ParseStats, find_lapsed, iter_events, open_text
from .snapshot import record_snapshot, write_lapsed


def cmd_codes(args: argparse.Namespace) -> int:
    codes = load_event_codes()
    stats = ParseStats()
    with open_text(Path(args.file)) as f:
        for _ in iter_events(f, stats):
            pass
    print(f"{'code':<8} {'count':>12}  {'role':<10} confirmed  description")
    for r in code_table(stats, codes):
        print(f"{r['code']:<8} {r['count']:>12,}  {r['role']:<10} {'-' if r['role'] == 'other' else 'yes' if r['confirmed'] else 'no':<9}  {r['description']}")
    if stats.malformed:
        print(f"\n{stats.malformed:,} malformed lines, e.g.:", *stats.malformed_examples, sep="\n  ")
    return 0


def cmd_spike(args: argparse.Namespace) -> int:
    codes, scope = load_event_codes(), load_scope()
    data_dir = Path(args.data_dir)
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = data_dir / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    snaps = [record_snapshot("maintfee", Path(args.maintfee), data_dir)]
    stats = ParseStats()
    with open_text(Path(args.maintfee)) as f:
        lapsed = find_lapsed(iter_events(f, stats), codes)
    write_lapsed(lapsed, run_dir / "lapsed.csv")

    cpc = None
    if args.cpc:
        snaps.append(record_snapshot("cpc", Path(args.cpc), data_dir))
        with open_cpc(Path(args.cpc)) as f:
            cpc = load_cpc(f, only=set(lapsed))

    funnel = build_funnel(stats, lapsed, scope, cpc)
    report = funnel_dict(funnel, stats, codes, scope)
    report["run_id"] = run_id
    report["sources"] = [s.__dict__ for s in snaps]

    if funnel.in_scope:
        lines = ["patent,primary_class,primary_is_inventive,matched_classes"]
        for pid, r in sorted(funnel.in_scope.items()):
            lines.append(f"{pid},{r.primary_class},{'Y' if r.primary_is_inventive else 'N'},{'|'.join(r.matched_classes)}")
        (run_dir / "in_scope.csv").write_text("\n".join(lines) + "\n")

    (run_dir / "funnel.json").write_text(json.dumps(report, indent=2) + "\n")
    md = funnel_markdown(report)
    (run_dir / "funnel.md").write_text(md)
    print(md)
    print(f"Run written to {run_dir}")
    return 0


def cmd_prescreen(args: argparse.Namespace) -> int:
    from .prescreen import load_prescreen
    from .sample import run_prescreen_abstracts, run_prescreen_descriptions

    if bool(args.abstracts) == bool(args.desc):
        raise SystemExit("give either --abstracts or --desc")
    if args.desc:
        summary = run_prescreen_descriptions(Path(args.run), [Path(d) for d in args.desc],
                                             load_scope(), load_prescreen())
        print(f"Screened: {summary['screened']:,} · text OK: {summary['text_ok']:,} · "
              f"passed: {summary['passed']:,} ({summary['pass_rate']:.1%})")
        for yr, c in summary["by_year"].items():
            print(f"  {yr}: {c['passed']:,} of {c['total']:,} ({c['passed'] / c['total']:.1%})")
    else:
        summary = run_prescreen_abstracts(Path(args.run), Path(args.abstracts), load_scope(), load_prescreen())
        print(f"In scope: {summary['in_scope']:,} · with abstract: {summary['with_abstract']:,} · "
              f"passed: {summary['passed']:,} ({summary['pass_rate']:.1%})")
    for cls, c in summary["by_class"].items():
        print(f"  {cls}: {c.get('passed', 0):,} of {c['total']:,} ({c.get('passed', 0) / c['total']:.1%})")
    print("By constraint type:", ", ".join(f"{t} {n:,}" for t, n in summary["by_type"].items()))
    return 0


def cmd_sample(args: argparse.Namespace) -> int:
    from .prescreen import load_prescreen
    from .sample import draw_sample, sample_summary

    rows = draw_sample(Path(args.run), [Path(d) for d in args.desc],
                       Path(args.titles) if args.titles else None,
                       Path(args.abstracts) if args.abstracts else None,
                       load_scope(), load_prescreen(), n=args.n, seed=args.seed)
    print(sample_summary(rows))
    print(f"Written to {Path(args.run) / 'sample'}")
    return 0


def cmd_judge(args: argparse.Namespace) -> int:
    import random
    from .judge import OllamaClient, check_model, judge_patents, load_judge_config
    from .text import load_text

    cfg = load_judge_config()
    client = OllamaClient(cfg.url, cfg.timeout)
    check_model(client, cfg)
    run = Path(args.run)
    cands = [json.loads(l) for l in (run / "prescreen_hits.jsonl").read_text().splitlines() if l.strip()]
    if args.n and args.n < len(cands):
        rng = random.Random(args.seed)
        by_year: dict[int, list] = {}
        for c in cands:
            by_year.setdefault(c["grant_year"], []).append(c)
        years = sorted(by_year)
        picked = []
        for i, y in enumerate(years):
            quota = args.n // len(years) + (1 if i < args.n % len(years) else 0)
            picked += rng.sample(by_year[y], min(quota, len(by_year[y])))
        cands = picked
    titles = load_text(Path(args.titles), "title", only={c["patent"] for c in cands}) if args.titles else {}

    def progress(done, total):
        print(f"\rJudged {done:,} of {total:,} sentences", end="", file=sys.stderr, flush=True)

    t0 = datetime.now(timezone.utc)
    results = judge_patents(client, cfg, Path(args.data_dir) / "cache" / "judge", cands, titles,
                            workers=args.workers, progress=progress)
    secs = (datetime.now(timezone.utc) - t0).total_seconds()
    print(file=sys.stderr)

    out = run / "judge"
    out.mkdir(exist_ok=True)
    with (out / "judgments.jsonl").open("w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    js = [j for r in results for j in r["judgments"]]
    fresh = [j for j in js if not j.get("cached") and j["verdict"] != "error"]
    summary = {
        "model": cfg.model, "model_digest": cfg.digest, "prompt_version": cfg.prompt_version,
        "patents": len(results), "patents_passed": sum(r["passed"] for r in results),
        "sentences": len(js), "yes": sum(j["verdict"] == "yes" for j in js),
        "errors": sum(j["verdict"] == "error" for j in js),
        "seconds_total": round(secs), "seconds_per_sentence": round(sum(j["seconds"] for j in fresh) / len(fresh), 2) if fresh else None,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    lines = ["# Local-model judgments", ""]
    for r in sorted(results, key=lambda r: (not r["passed"], r["grant_year"], r["patent"])):
        lines.append(f"## {'PASS' if r['passed'] else 'drop'} · {r['patent']} ({r['grant_year']}, {r['class']}) {r['title']}")
        lines.append("")
        for j in r["judgments"]:
            what = f" — {j['what_was_limited']}" if j["what_was_limited"] else ""
            lines.append(f"- **{j['verdict']}** [{j['type']}]{what}: {j['sentence']}")
            lines.append(f"  - _{j['reason']}_")
        lines.append("")
    (out / "review.md").write_text("\n".join(lines))
    print(json.dumps(summary, indent=2))
    print(f"Written to {out}")
    return 0


def _passed(run: Path) -> list[dict]:
    rows = [json.loads(l) for l in (run / "judge" / "judgments.jsonl").read_text().splitlines() if l.strip()]
    return [r for r in rows if r["passed"]]


def cmd_plain(args: argparse.Namespace) -> int:
    from .judge import OllamaClient, check_model, load_judge_config
    from .plain import run_plain
    from .text import load_text

    cfg = load_judge_config()
    client = OllamaClient(cfg.url, cfg.timeout)
    check_model(client, cfg)
    run = Path(args.run)
    rows = _passed(run)
    ids = {r["patent"] for r in rows}
    print("Loading abstracts…", file=sys.stderr)
    abstracts = load_text(Path(args.abstracts), "abstract", only=ids)
    (run / "judge" / "abstracts.json").write_text(json.dumps(abstracts))

    def progress(done, total):
        print(f"\rWrote {done:,} of {total:,}", end="", file=sys.stderr, flush=True)

    out = run_plain(client, cfg, Path(args.data_dir) / "cache" / "plain", [r["patent"] for r in rows],
                    {r["patent"]: r["title"] for r in rows}, abstracts, progress)
    print(file=sys.stderr)
    (run / "judge" / "plain.json").write_text(json.dumps(out, indent=1))
    print(f"{sum(bool(v['plain_title']) for v in out.values()):,} of {len(out):,} got a plain title")
    return 0


def cmd_owners(args: argparse.Namespace) -> int:
    from .owners import read_lapsed, scan_assignees
    from .text import open_table

    run, path = Path(args.run), Path(args.assignees)
    print("Recording the source checksum…", file=sys.stderr)
    record_snapshot("assignee", path, Path(args.data_dir))
    lapsed, window = read_lapsed(run / "lapsed.csv")
    ideas = {r["patent"] for r in _passed(run)}
    print(f"Reading owners ({len(lapsed):,} lapsed patents in the window)…", file=sys.stderr)
    with open_table(path) as f:
        out = scan_assignees(f, lapsed, window, ideas)
    (run / "owners").mkdir(exist_ok=True)
    (run / "owners" / "owners.json").write_text(json.dumps(out["owners"], indent=1))
    (run / "owners" / "companies.json").write_text(json.dumps(out["companies"], indent=1))
    c = out["companies"]
    print(f"{len(out['owners']):,} of {len(ideas):,} ideas have an owner on record; "
          f"{len(c['top']):,} companies with 200+ patents in {c['window'][0]}-{c['window'][1]}")
    for t in c["top"][:10]:
        print(f"  {t['name']}: let go {t['let_go']:,} of {t['patents']:,} ({t['share']:.0%})")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    from .build import build_dataset

    out = build_dataset(Path(args.run), Path(args.out))
    print(json.dumps(out, indent=2))
    return 0


def cmd_site(args: argparse.Namespace) -> int:
    from .site import build_site

    n = build_site(Path(args.dataset), Path(args.out))
    print(f"Wrote {n:,} pages to {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bit", description="Before Its Time pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("codes", help="count event codes in a maintenance fee file")
    c.add_argument("file")
    c.set_defaults(func=cmd_codes)

    s = sub.add_parser("spike", help="run the M1 data spike funnel")
    s.add_argument("--maintfee", required=True, help="maintenance fee events file (.txt or .zip)")
    s.add_argument("--cpc", help="PatentsView g_cpc_current table (.tsv or .zip)")
    s.add_argument("--data-dir", default="data")
    s.add_argument("--run-id")
    s.set_defaults(func=cmd_spike)

    pr = sub.add_parser("prescreen", help="keyword pre-screen over in-scope abstracts")
    pr.add_argument("--run", required=True, help="spike run directory (has in_scope.csv)")
    pr.add_argument("--abstracts", help="g_patent_abstract table (.tsv or .zip)")
    pr.add_argument("--desc", action="append", help="g_detail_desc_text_YYYY (repeatable)")
    pr.set_defaults(func=cmd_prescreen)

    sa = sub.add_parser("sample", help="draw the full-text sample and check it")
    sa.add_argument("--run", required=True)
    sa.add_argument("--desc", required=True, action="append", help="g_detail_desc_text_YYYY (repeatable)")
    sa.add_argument("--titles", help="g_patent table, for titles")
    sa.add_argument("--abstracts", help="g_patent_abstract table, to compare abstract vs description")
    sa.add_argument("--n", type=int, default=100)
    sa.add_argument("--seed", type=int, default=1)
    sa.set_defaults(func=cmd_sample)

    jd = sub.add_parser("judge", help="local-model judge of pre-screen sentences (free, offline)")
    jd.add_argument("--run", required=True)
    jd.add_argument("--titles", help="g_patent table, for titles")
    jd.add_argument("--n", type=int, help="judge a year-balanced random subset of N patents")
    jd.add_argument("--seed", type=int, default=1)
    jd.add_argument("--workers", type=int, default=1)
    jd.add_argument("--data-dir", default="data")
    jd.set_defaults(func=cmd_judge)

    pl = sub.add_parser("plain", help="plain-language titles for kept patents (free local model)")
    pl.add_argument("--run", required=True)
    pl.add_argument("--abstracts", required=True, help="g_patent_abstract table")
    pl.add_argument("--data-dir", default="data")
    pl.set_defaults(func=cmd_plain)

    ow = sub.add_parser("owners", help="patent owners and which companies let patents go (PatentsView assignees)")
    ow.add_argument("--run", required=True)
    ow.add_argument("--assignees", required=True, help="g_assignee_disambiguated table (.tsv or .zip)")
    ow.add_argument("--data-dir", default="data")
    ow.set_defaults(func=cmd_owners)

    bd = sub.add_parser("build", help="map to curves, score, and write the dataset (P6-P8)")
    bd.add_argument("--run", required=True)
    bd.add_argument("--out", default="dataset")
    bd.set_defaults(func=cmd_build)

    st = sub.add_parser("site", help="generate the static website from the dataset (P11)")
    st.add_argument("--dataset", default="dataset")
    st.add_argument("--out", default="site")
    st.set_defaults(func=cmd_site)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
