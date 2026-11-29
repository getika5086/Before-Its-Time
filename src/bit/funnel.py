"""M1 data spike funnel (BRD: Run model > Cost estimate; Milestone 1).

Counts how many patents survive each step, so the LLM budget can be set from
data. Steps that later milestones build (full text, pre-screen, cost per 1,000)
are listed as not measured rather than guessed.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .config import EventCodes, Scope
from .cpc import CpcCode, ScopeResult, grant_year_ok, primary_in_scope_class, scope_all
from .maintfee import LapsedPatent, ParseStats, is_utility

NOT_MEASURED = [
    ("with full text", "Needs P3 enrich (full text for a 100-patent sample)"),
    ("past pre-screen", "Needs P4 pre-screen"),
    ("cost per 1,000 patents (P5-P10)", "Needs the LLM stages"),
]


@dataclass
class Funnel:
    steps: list[tuple[str, int]] = field(default_factory=list)
    per_class: Counter = field(default_factory=Counter)
    per_area: Counter = field(default_factory=Counter)
    no_inventive_code: int = 0
    in_scope: dict[str, ScopeResult] = field(default_factory=dict)
    cpc_used: bool = False


def build_funnel(
    stats: ParseStats,
    lapsed: dict[str, LapsedPatent],
    scope: Scope,
    cpc: dict[str, list[CpcCode]] | None,
) -> Funnel:
    f = Funnel()
    f.steps.append(("maintenance fee events parsed", stats.events))
    f.steps.append(("patents lapsed, not reinstated", len(lapsed)))
    utility = [p for p in lapsed.values() if is_utility(p.patent)]
    f.steps.append(("utility patents", len(utility)))
    recent = [p for p in utility if grant_year_ok(p, scope)]
    f.steps.append((f"granted {scope.min_grant_year} or later", len(recent)))
    if cpc is None:
        return f
    f.cpc_used = True
    with_cpc = [p for p in recent if p.patent in cpc]
    f.steps.append(("with CPC data", len(with_cpc)))
    results = scope_all(with_cpc, cpc, scope)
    f.in_scope = {k: r for k, r in results.items() if r.in_scope}
    f.steps.append(("in an in-scope class", len(f.in_scope)))
    for r in f.in_scope.values():
        cls = primary_in_scope_class(r, scope)
        f.per_class[cls] += 1
        f.per_area[scope.classes[cls]] += 1
        if not r.primary_is_inventive:
            f.no_inventive_code += 1
    return f


def funnel_dict(f: Funnel, stats: ParseStats, codes: EventCodes, scope: Scope) -> dict:
    return {
        "steps": [{"step": s, "count": n} for s, n in f.steps],
        "not_measured": [{"step": s, "why": w} for s, w in NOT_MEASURED],
        "per_class": dict(sorted(f.per_class.items())),
        "per_area": dict(sorted(f.per_area.items())),
        "in_scope_without_inventive_code": f.no_inventive_code,
        "parse": {
            "lines": stats.lines,
            "events": stats.events,
            "malformed": stats.malformed,
            "malformed_examples": stats.malformed_examples,
        },
        "event_codes": code_table(stats, codes),
        "config": {"event_codes_version": codes.version, "scope_version": scope.version},
    }


def code_table(stats: ParseStats, codes: EventCodes) -> list[dict]:
    rows = []
    for code, n in stats.codes.most_common():
        rows.append({
            "code": code,
            "count": n,
            "role": codes.role(code),
            "description": codes.descriptions.get(code, ""),
            "confirmed": code in codes.roles and code not in codes.unconfirmed,
        })
    for code in sorted(set(codes.roles) - set(stats.codes)):
        rows.append({"code": code, "count": 0, "role": codes.role(code),
                     "description": codes.descriptions[code], "confirmed": code not in codes.unconfirmed})
    return rows


def funnel_markdown(d: dict) -> str:
    out = ["# M1 data spike: funnel", "", "| Step | Patents |", "| --- | ---: |"]
    out += [f"| {s['step']} | {s['count']:,} |" for s in d["steps"]]
    out += [f"| {s['step']} | not measured yet ({s['why']}) |" for s in d["not_measured"]]
    if d["per_class"]:
        out += ["", "## In scope, by class", "", "| Class | Patents |", "| --- | ---: |"]
        out += [f"| {c} | {n:,} |" for c, n in d["per_class"].items()]
        out += ["", "## In scope, by area", "", "| Area | Patents |", "| --- | ---: |"]
        out += [f"| {a} | {n:,} |" for a, n in d["per_area"].items()]
        out += ["", f"In-scope patents with no inventive CPC code (primary taken from first code): "
                    f"{d['in_scope_without_inventive_code']:,}"]
    p = d["parse"]
    out += ["", "## Parsing", "", f"Lines: {p['lines']:,} · events: {p['events']:,} · malformed: {p['malformed']:,}"]
    out += [f"- {e}" for e in p["malformed_examples"]]
    unconfirmed = [r["code"] for r in d["event_codes"] if r["role"] != "other" and not r["confirmed"]]
    if unconfirmed:
        out += ["", f"**Unconfirmed status codes in use:** {', '.join(unconfirmed)}. "
                    "Confirm against the USPTO data dictionary, then set `confirmed: true` in config/event_codes.json."]
    return "\n".join(out) + "\n"
