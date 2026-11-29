"""Command line: `bit codes`, `bit spike`.

    bit codes MAINTFEE_FILE
        List every event code in the file with its count and configured role.

    bit spike --maintfee FILE [--cpc FILE] [--previous RUN_DIR] [--data-dir data]
        Run the M1 data spike: snapshot the source, find lapsed patents, apply
        v1 scope, and write the funnel to data/runs/<run-id>/.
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
from .snapshot import diff_lapsed, read_lapsed, record_snapshot, write_lapsed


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

    if args.previous:
        diff = diff_lapsed(read_lapsed(Path(args.previous) / "lapsed.csv"), lapsed)
        report["diff"] = {"previous": args.previous, "newly_lapsed": len(diff.newly_lapsed),
                          "no_longer_lapsed": len(diff.no_longer_lapsed), "unchanged": diff.unchanged}
        (run_dir / "newly_lapsed.txt").write_text("\n".join(diff.newly_lapsed) + "\n")
        (run_dir / "no_longer_lapsed.txt").write_text("\n".join(diff.no_longer_lapsed) + "\n")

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


def cmd_download(args: argparse.Namespace) -> int:
    from . import download as dl

    key = dl.api_key()
    spec = dl.PRODUCTS[args.source]
    files = dl.list_files(spec["product"], key)
    if args.list:
        for f in sorted(files, key=lambda f: (f.released, f.name)):
            size = f"{f.size / 1e6:,.0f} MB" if f.size else "size unknown"
            print(f"{f.released:<12} {size:>12}  {f.name}")
        return 0
    f = dl.pick(files, spec["match"])
    size = f"{f.size / 1e6:,.0f} MB" if f.size else "size unknown"
    print(f"Downloading {f.name} ({size}, released {f.released or 'unknown'})")
    path = dl.download(f, Path(args.dest), key)
    print(f"Saved to {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bit", description="Before Its Time pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("download", help="download a source file from the USPTO Open Data Portal")
    d.add_argument("source", choices=["maintfee", "cpc"])
    d.add_argument("--list", action="store_true", help="list available files instead of downloading")
    d.add_argument("--dest", default="data/raw")
    d.set_defaults(func=cmd_download)

    c = sub.add_parser("codes", help="count event codes in a maintenance fee file")
    c.add_argument("file")
    c.set_defaults(func=cmd_codes)

    s = sub.add_parser("spike", help="run the M1 data spike funnel")
    s.add_argument("--maintfee", required=True, help="maintenance fee events file (.txt or .zip)")
    s.add_argument("--cpc", help="PatentsView g_cpc_current table (.tsv or .zip)")
    s.add_argument("--previous", help="previous run directory, for the lapse diff")
    s.add_argument("--data-dir", default="data")
    s.add_argument("--run-id")
    s.set_defaults(func=cmd_spike)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
