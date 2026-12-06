"""Assemble the published dataset (P6-P8 + P9 templates) from a judged run.

Inputs in RUN: judge/judgments.jsonl (S1 verdicts), judge/plain.json and
judge/abstracts.json (optional, from `bit plain`), lapsed.csv (dates).
Outputs in OUT: ideas.json (canonical), ideas.csv, constraints.csv, curves.json, meta.json.
"""

from __future__ import annotations

import csv
import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

from .config import CONFIG_DIR, load_scope
from .curves import READINESS, compare, load_registry, match_curve, readiness, times
from .judge import TYPE_PRIORITY, load_judge_config
from .plain import PROMPT_VERSION as PLAIN_PROMPT, first_sentence

DATASET_VERSION = "1.0.0"

GENERIC_HELD_BACK = {
    "cost": "a key part cost too much",
    "energy": "it needed too much power",
    "compute": "it needed too much computing power",
    "storage": "it needed too much memory or storage",
    "size_weight": "it was too big or too heavy",
    "connectivity": "connections were too slow",
}
TYPE_LABEL = {
    "cost": "cost of a part", "energy": "power and battery", "compute": "computing power",
    "storage": "memory and storage", "size_weight": "size and weight", "connectivity": "connection speed",
}


def _dates(run: Path, ids: set[str]) -> dict[str, dict]:
    out = {}
    with (run / "lapsed.csv").open() as f:
        for r in csv.DictReader(f):
            if r["patent"] in ids:
                out[r["patent"]] = r
    return out


def _fee(granted: str, lapsed: str) -> str:
    yrs = (date.fromisoformat(lapsed) - date.fromisoformat(granted)).days / 365.25
    return "3½-year" if yrs < 5.5 else "7½-year" if yrs < 9.5 else "11½-year"


def _type_of(j: dict) -> str:
    t = j.get("type") or "none"
    return t if t in GENERIC_HELD_BACK else (j.get("prescreen_type") if j.get("prescreen_type") in GENERIC_HELD_BACK else "cost")


def build_record(r: dict, dates: dict, plain: dict, abstract: str, reg, areas: dict) -> dict:
    filed_year = int(dates["filed"][:4])
    seen, cons = set(), []
    for j in r["judgments"]:
        if j["verdict"] != "yes" or j["sentence"] in seen:
            continue
        seen.add(j["sentence"])
        ctype = _type_of(j)
        cid = match_curve(ctype, j["sentence"], j.get("what_was_limited", ""), r["title"], r["class"])
        cons.append({"type": ctype, "quote": j["sentence"], "what_was_limited": j.get("what_was_limited", ""),
                     **compare(reg, cid, filed_year)})
    checkable = [c for c in cons if c["checkable"]]
    if checkable:
        head = max(checkable, key=lambda c: c["factor"])
    else:
        head = min(cons, key=lambda c: TYPE_PRIORITY.index(c["type"]) if c["type"] in TYPE_PRIORITY else 99)
    cons.remove(head)
    cons.insert(0, head)
    level = readiness(reg, head.get("factor"))
    curve = reg.curves[head["curve_id"]].meta if head["checkable"] else None

    title = r["title"].strip()
    plain_title = (plain or {}).get("plain_title") or ""
    one_line = (plain or {}).get("one_line") or first_sentence(abstract)
    held_back = curve["held_back"] if curve else GENERIC_HELD_BACK[head["type"]]
    changed = (curve["change_phrase"].format(n=times(head["factor"])) if curve and head["factor"] >= 1.05
               else "it has barely changed since" if curve else "we can't measure this one yet")
    lapsed_year = int(dates["lapsed"][:4])
    return {
        "patent": r["patent"],
        "title": title,
        "plain_title": plain_title,
        "display_title": plain_title or title,
        "one_line": one_line,
        "one_line_is_plain": bool((plain or {}).get("one_line")),
        "abstract": " ".join((abstract or "").split()),
        "area": areas[r["class"]],
        "cpc_primary": r["class"],
        "filed": dates["filed"], "granted": dates["granted"], "lapsed": dates["lapsed"],
        "filed_year": filed_year, "lapsed_year": lapsed_year,
        "status": "published",
        "patent_status": f"Ended in {lapsed_year}, when the owner stopped paying the {_fee(dates['granted'], dates['lapsed'])} renewal fee.",
        "readiness": level,
        "readiness_label": READINESS[level][0],
        "factor": head.get("factor"),
        "held_back": held_back,
        "changed": changed,
        "constraints": cons,
    }


def build_dataset(run: Path, out: Path) -> dict:
    reg = load_registry()
    scope = load_scope()
    areas = scope.classes
    rows = [json.loads(l) for l in (run / "judge" / "judgments.jsonl").read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r["passed"]]
    plain = json.loads((run / "judge" / "plain.json").read_text()) if (run / "judge" / "plain.json").exists() else {}
    abstracts = json.loads((run / "judge" / "abstracts.json").read_text()) if (run / "judge" / "abstracts.json").exists() else {}
    dates = _dates(run, {r["patent"] for r in rows})
    ideas = [build_record(r, dates[r["patent"]], plain.get(r["patent"]), abstracts.get(r["patent"], ""), reg, areas)
             for r in rows if r["patent"] in dates]
    owners_dir = run / "owners"
    owners = json.loads((owners_dir / "owners.json").read_text()) if (owners_dir / "owners.json").exists() else {}
    for i in ideas:
        o = owners.get(i["patent"])
        i["owner"] = o["owner"] if o else ("" if not owners else "the inventors")
        i["owner_kind"] = o["owner_kind"] if o else ("" if not owners else "inventors")
    ideas.sort(key=lambda i: (["ready", "closer", "unknown"].index(i["readiness"]), -(i["factor"] or 0), i["patent"]))

    out.mkdir(parents=True, exist_ok=True)
    jcfg = load_judge_config()
    meta = {
        "dataset_version": DATASET_VERSION,
        "built": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "ideas": len(ideas),
        "by_readiness": {k: sum(i["readiness"] == k for i in ideas) for k in READINESS},
        "by_area": {a: sum(i["area"] == a for i in ideas) for a in sorted(set(areas.values()))},
        "grant_years_read": sorted({r["grant_year"] for r in rows}),
        "registry_version": reg.version,
        "model": jcfg.model, "model_digest": jcfg.digest,
        "prompt_versions": {"judge": jcfg.prompt_version, "plain": PLAIN_PROMPT},
        "sources": [{k: v for k, v in json.loads(p.read_text()).items() if k != "path"}
                    for p in sorted((run.parent.parent / "sources").rglob("*.json"))],
    }
    (out / "ideas.json").write_text(json.dumps({"meta": meta, "ideas": ideas}, indent=1))
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    shutil.copy(CONFIG_DIR / "curves.json", out / "curves.json")
    if (owners_dir / "companies.json").exists():
        shutil.copy(owners_dir / "companies.json", out / "companies.json")
    elif (out / "companies.json").exists():
        (out / "companies.json").unlink()
    with (out / "ideas.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patent", "display_title", "official_title", "area", "cpc_primary", "filed", "granted", "lapsed",
                    "readiness", "factor", "held_back", "changed", "headline_quote", "headline_curve", "owner"])
        for i in ideas:
            h = i["constraints"][0]
            w.writerow([i["patent"], i["display_title"], i["title"], i["area"], i["cpc_primary"], i["filed"], i["granted"],
                        i["lapsed"], i["readiness_label"], f"{i['factor']:.2f}" if i["factor"] else "", i["held_back"],
                        i["changed"], h["quote"], h["curve_id"] or "", i.get("owner", "")])
    with (out / "constraints.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patent", "type", "quote", "curve_id", "baseline_year", "baseline_value", "latest_year", "latest_value", "factor", "cleared"])
        for i in ideas:
            for c in i["constraints"]:
                w.writerow([i["patent"], c["type"], c["quote"], c["curve_id"] or "", c.get("baseline_year", ""),
                            c.get("baseline_value", ""), c.get("latest_year", ""), c.get("latest_value", ""),
                            f"{c['factor']:.3f}" if c.get("factor") else "", c.get("cleared", "")])
    return meta
