"""M1 text work: pre-screen all in-scope abstracts, and draw the full-text sample.

    run_prescreen_abstracts  -> how many in-scope patents state a limit in the abstract
    draw_sample              -> ~100 in-scope patents from the downloaded description
                                years, balanced across classes, with text quality and
                                pre-screen results on the full description
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .config import Scope
from .prescreen import PrescreenConfig, ScreenResult, screen
from .text import Quality, open_table, iter_text, load_text, text_quality


# --- run directory inputs -------------------------------------------------------

def read_in_scope(run_dir: Path, scope: Scope) -> dict[str, str]:
    """patent -> counted class (primary class if in scope, else first matched)."""
    out = {}
    with (run_dir / "in_scope.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            matched = r["matched_classes"].split("|")
            out[r["patent"]] = r["primary_class"] if r["primary_class"] in scope.classes else matched[0]
    return out


def read_grant_years(run_dir: Path, only: set[str]) -> dict[str, int]:
    out = {}
    with (run_dir / "lapsed.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            if r["patent"] in only:
                out[r["patent"]] = int(r["granted"][:4])
    return out


# --- pre-screen over abstracts ----------------------------------------------------

def run_prescreen_abstracts(run_dir: Path, abstracts: Path, scope: Scope, cfg: PrescreenConfig) -> dict:
    classes = read_in_scope(run_dir, scope)
    by_class = defaultdict(Counter)
    by_type = Counter()
    out_csv = run_dir / "prescreen_abstracts.csv"
    seen = 0
    with open_table(abstracts) as f, out_csv.open("w", newline="") as out:
        w = csv.writer(out)
        w.writerow(["patent", "class", "passed", "types", "hits"])
        for pid, text in iter_text(f, "abstract", only=set(classes)):
            seen += 1
            r = screen(pid, text, cfg)
            cls = classes[pid]
            by_class[cls]["total"] += 1
            if r.passed:
                by_class[cls]["passed"] += 1
                by_type.update(t for t in r.types if t in cfg.scored)
            w.writerow([pid, cls, "Y" if r.passed else "N", "|".join(r.types), len(r.hits)])
    passed = sum(c["passed"] for c in by_class.values())
    summary = {
        "prescreen_version": cfg.version,
        "in_scope": len(classes),
        "with_abstract": seen,
        "passed": passed,
        "pass_rate": round(passed / seen, 4) if seen else 0,
        "by_class": {k: dict(v) for k, v in sorted(by_class.items())},
        "by_type": dict(by_type.most_common()),
    }
    (run_dir / "prescreen_abstracts.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


# --- pre-screen over full descriptions ----------------------------------------------

def run_prescreen_descriptions(run_dir: Path, desc_files: list[Path], scope: Scope, cfg: PrescreenConfig) -> dict:
    """Screen every in-scope patent found in the given description files.

    Writes prescreen_desc.csv (one row per patent) and prescreen_hits.jsonl
    (matched sentences for every patent that passed: the golden-set candidate pool).
    """
    classes = read_in_scope(run_dir, scope)
    years = read_grant_years(run_dir, set(classes))
    by_year = defaultdict(Counter)
    by_class = defaultdict(Counter)
    by_type = Counter()
    with (run_dir / "prescreen_desc.csv").open("w", newline="") as out, \
         (run_dir / "prescreen_hits.jsonl").open("w") as hits_out:
        w = csv.writer(out)
        w.writerow(["patent", "grant_year", "class", "text_ok", "passed", "types", "hits"])
        for path in desc_files:
            with open_table(path) as f:
                for pid, text in iter_text(f, "description", only=set(classes)):
                    q = text_quality(text)
                    r = screen(pid, text, cfg) if q.ok else ScreenResult(pid)
                    yr, cls = years.get(pid, 0), classes[pid]
                    for c in (by_year[yr], by_class[cls]):
                        c["total"] += 1
                        c["text_ok"] += q.ok
                        c["passed"] += r.passed
                    if r.passed:
                        by_type.update(t for t in r.types if t in cfg.scored)
                        hits_out.write(json.dumps({
                            "patent": pid, "grant_year": yr, "class": cls, "types": r.types,
                            "hits": [{"type": h.type, "sentence": h.sentence} for h in r.hits],
                        }) + "\n")
                    w.writerow([pid, yr, cls, "Y" if q.ok else "N", "Y" if r.passed else "N",
                                "|".join(r.types), len(r.hits)])
    total = sum(c["total"] for c in by_year.values())
    passed = sum(c["passed"] for c in by_year.values())
    summary = {
        "prescreen_version": cfg.version,
        "files": [p.name for p in desc_files],
        "screened": total,
        "text_ok": sum(c["text_ok"] for c in by_year.values()),
        "passed": passed,
        "pass_rate": round(passed / total, 4) if total else 0,
        "by_year": {str(k): dict(v) for k, v in sorted(by_year.items())},
        "by_class": {k: dict(v) for k, v in sorted(by_class.items())},
        "by_type": dict(by_type.most_common()),
    }
    (run_dir / "prescreen_desc.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


# --- full-text sample -------------------------------------------------------------

@dataclass
class SampleRow:
    patent: str
    year: int
    cls: str
    title: str
    quality: Quality
    desc: ScreenResult
    abstract: ScreenResult


def pick_balanced(candidates: dict[str, str], n: int, seed: int) -> list[str]:
    """Round-robin across classes (sorted), random within a class, fixed seed."""
    rng = random.Random(seed)
    pools = defaultdict(list)
    for pid in sorted(candidates):
        pools[candidates[pid]].append(pid)
    for pool in pools.values():
        rng.shuffle(pool)
    picked = []
    while len(picked) < n and any(pools.values()):
        for cls in sorted(pools):
            if pools[cls] and len(picked) < n:
                picked.append(pools[cls].pop())
    return picked


def draw_sample(run_dir: Path, desc_files: list[Path], titles: Path | None, abstracts: Path | None,
                scope: Scope, cfg: PrescreenConfig, n: int = 100, seed: int = 1) -> list[SampleRow]:
    classes = read_in_scope(run_dir, scope)
    years = read_grant_years(run_dir, set(classes))
    per_file = [n // len(desc_files) + (1 if i < n % len(desc_files) else 0) for i in range(len(desc_files))]

    chosen: dict[str, str] = {}
    for path, quota in zip(desc_files, per_file):
        # Pass 1: which in-scope patents does this file hold? (reads ids only)
        with open_table(path) as f:
            present = {pid for pid, _ in iter_text(f, "description", only=set(classes))}
        cands = {pid: classes[pid] for pid in present}
        picked = pick_balanced(cands, quota, seed)
        # Pass 2: load just the picked descriptions
        chosen.update(load_text(path, "description", only=set(picked)))

    ids = set(chosen)
    title_map = load_text(titles, "title", only=ids) if titles else {}
    abs_map = load_text(abstracts, "abstract", only=ids) if abstracts else {}

    rows = []
    for pid in sorted(chosen, key=lambda p: (years.get(p, 0), classes[p], p)):
        rows.append(SampleRow(
            patent=pid, year=years.get(pid, 0), cls=classes[pid], title=title_map.get(pid, ""),
            quality=text_quality(chosen[pid]),
            desc=screen(pid, chosen[pid], cfg),
            abstract=screen(pid, abs_map.get(pid, ""), cfg),
        ))
    write_sample(run_dir / "sample", rows, chosen)
    return rows


def write_sample(out: Path, rows: list[SampleRow], texts: dict[str, str]) -> None:
    (out / "text").mkdir(parents=True, exist_ok=True)
    with (out / "sample.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patent", "grant_year", "class", "title", "text_ok", "text_reason", "chars",
                    "clean_token_ratio", "hyphen_breaks", "desc_passed", "desc_types", "desc_hits",
                    "abstract_passed"])
        for r in rows:
            q = r.quality
            w.writerow([r.patent, r.year, r.cls, r.title, "Y" if q.ok else "N", q.reason, q.chars,
                        f"{q.clean_token_ratio:.3f}", q.hyphen_breaks, "Y" if r.desc.passed else "N",
                        "|".join(r.desc.types), len(r.desc.hits), "Y" if r.abstract.passed else "N"])
    for r in rows:
        (out / "text" / f"{r.patent}.txt").write_text(texts[r.patent])
    lines = ["# Pre-screen hits in the sample", ""]
    for r in rows:
        if not r.desc.hits:
            continue
        lines += [f"## {r.patent} ({r.year}, {r.cls}) {r.title}", ""]
        lines += [f"- **{h.type}**: {h.sentence}" for h in r.desc.hits]
        lines.append("")
    (out / "hits.md").write_text("\n".join(lines))


def sample_summary(rows: list[SampleRow]) -> str:
    n = len(rows)
    if not n:
        return "No sample drawn: none of the in-scope patents are in the description files given.\n"
    ok = [r for r in rows if r.quality.ok]
    desc_pass = [r for r in ok if r.desc.passed]
    abs_pass = [r for r in ok if r.abstract.passed]
    by_year = Counter(r.year for r in rows)
    out = [
        f"Sample: {n} patents ({', '.join(f'{y}: {c}' for y, c in sorted(by_year.items()))})",
        f"Text quality OK: {len(ok)} of {n}",
        f"Pre-screen pass on full description: {len(desc_pass)} of {len(ok)} with OK text",
        f"Pre-screen pass on abstract only:    {len(abs_pass)} of {len(ok)} with OK text",
    ]
    bad = [r for r in rows if not r.quality.ok]
    if bad:
        out.append("Text quality failures:")
        out += [f"  {r.patent} ({r.year}): {r.quality.reason}" for r in bad]
    return "\n".join(out) + "\n"
