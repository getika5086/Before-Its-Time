"""Command line: `bit codes`, `bit spike`, `bit prescreen`, `bit sample`.

    bit codes MAINTFEE_FILE
        List every event code in the file with its count and configured role.

    bit spike --maintfee FILE [--cpc FILE] [--data-dir data]
        Run the M1 data spike: record source checksums, find lapsed patents,
        apply v1 scope, and write the funnel to data/runs/<run-id>/.

    bit prescreen --run RUN_DIR --abstracts g_patent_abstract.tsv.zip
        Keyword pre-screen (P4) over the abstracts of every in-scope patent.

    bit sample --run RUN_DIR --desc g_detail_desc_text_YYYY.zip [--desc ...]
               [--titles g_patent.tsv.zip] [--abstracts g_patent_abstract.tsv.zip] [--n 100]
        Draw the full-text sample, balanced across classes; check text quality
        and pre-screen each description. Writes RUN_DIR/sample/.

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
    from .sample import run_prescreen_abstracts

    summary = run_prescreen_abstracts(Path(args.run), Path(args.abstracts), load_scope(), load_prescreen())
    print(f"In scope: {summary['in_scope']:,} · with abstract: {summary['with_abstract']:,} · "
          f"passed: {summary['passed']:,} ({summary['pass_rate']:.1%})")
    for cls, c in summary["by_class"].items():
        print(f"  {cls}: {c.get('passed', 0):,} of {c['total']:,}")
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
    pr.add_argument("--abstracts", required=True, help="g_patent_abstract table (.tsv or .zip)")
    pr.set_defaults(func=cmd_prescreen)

    sa = sub.add_parser("sample", help="draw the full-text sample and check it")
    sa.add_argument("--run", required=True)
    sa.add_argument("--desc", required=True, action="append", help="g_detail_desc_text_YYYY (repeatable)")
    sa.add_argument("--titles", help="g_patent table, for titles")
    sa.add_argument("--abstracts", help="g_patent_abstract table, to compare abstract vs description")
    sa.add_argument("--n", type=int, default=100)
    sa.add_argument("--seed", type=int, default=1)
    sa.set_defaults(func=cmd_sample)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
