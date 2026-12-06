"""Who owned each patent, and which companies let the most patents go (feature #8).

Input: PatentsView g_assignee_disambiguated (patent_id, assignee_sequence,
disambig_assignee_organization, disambig_assignee_individual_name_first/last,
assignee_type, ...) plus the run's lapsed.csv. Deterministic, no AI.

The comparison window is every utility patent granted 1990-2013. Patent numbers
rise with grant date, so the window is a range of patent numbers, and every
patent in it has had all three renewal deadlines by now. A patent with no
assignee on record belongs to its inventors.
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import TextIO

from .maintfee import normalize_patent_number

WINDOW = (1990, 2013)
# PatentsView assignee_type: 2/3 company (US/foreign), 4/5 person, 6/7 government.
KIND = {"2": "company", "3": "company", "4": "person", "5": "person", "6": "government", "7": "government"}
STAGES = ("3½-year", "7½-year", "11½-year")

_SUFFIX = re.compile(
    r"(,?\s+(incorporated|inc\.?|corporation|corp\.?|company|co\.?|limited|ltd\.?|llc|l\.l\.c\.|l\.p\.|plc|gmbh|ag|se|s\.a\.|n\.v\.|nv|b\.v\.|"
    r"kabushiki kaisha|k\.k\.|co\.,? ltd\.?|aktiengesellschaft|ab|oy|a/s|s\.p\.a\.|pty))+\.?$", re.I)
# Everyday names for the big owners. PatentsView labels clusters with a company's
# current name (so older Samsung Electronics patents read "Samsung Display"), and
# keeps some spellings apart; these merge them under the name people know.
ALIAS = {
    "INTERNATIONAL BUSINESS MACHINES": "IBM",
    "SAMSUNG DISPLAY": "Samsung", "SAMSUNG ELECTRONICS": "Samsung", "SAMSUNG SDI": "Samsung",
    "SONY GROUP": "Sony", "SONY": "Sony",
    "KABUSHIKI KAISHA TOSHIBA": "Toshiba", "TOSHIBA": "Toshiba",
    "PANASONIC HOLDINGS": "Panasonic", "PANASONIC": "Panasonic", "MATSUSHITA ELECTRIC INDUSTRIAL": "Panasonic",
    "TOYOTA JIDOSHA": "Toyota",
    "KONINKLIJKE PHILIPS ELECTRONICS": "Philips", "KONINKLIJKE PHILIPS": "Philips", "U.S. PHILIPS": "Philips",
    "HEWLETT-PACKARD DEVELOPMENT COMPANY": "HP", "HEWLETT-PACKARD COMPANY": "HP", "HEWLETT-PACKARD DEVELOPMENT": "HP", "HEWLETT-PACKARD": "HP",
    "HON HAI PRECISION IND.": "Hon Hai (Foxconn)", "HON HAI PRECISION INDUSTRY": "Hon Hai (Foxconn)",
    "GM GLOBAL TECHNOLOGY OPERATIONS": "General Motors", "GENERAL MOTORS": "General Motors",
    "E.I. DU PONT DE NEMOURS AND": "DuPont",
    "3M INNOVATIVE PROPERTIES": "3M",
    "CISCO TECHNOLOGY": "Cisco",
    "HONEYWELL INTERNATIONAL": "Honeywell",
    "BROTHER KOGYO": "Brother",
    "AT&T INTELLECTUAL PROPERTY I": "AT&T",
    "THE REGENTS OF THE UNIVERSITY OF CALIFORNIA": "University of California",
    "BASF": "BASF",
    "THE PROCTER & GAMBLE": "Procter & Gamble",
    "THE BOEING": "Boeing",
    "TAIWAN SEMICONDUCTOR MANUFACTURING": "TSMC",
    "SILVERBROOK RESEARCH": "Silverbrook Research",
    "TENCENT TECHNOLOGY (SHENZHEN)": "Tencent",
    "EASTMAN KODAK": "Kodak",
    "ROBERT BOSCH": "Bosch",
    "QUALCOMM": "Qualcomm",
    "FUJIFILM": "Fujifilm",
    "ELECTRONICS AND TELECOMMUNICATIONS RESEARCH INSTITUTE": "ETRI (Korea)",
    "TELEFONAKTIEBOLAGET LM ERICSSON (PUBL)": "Ericsson", "TELEFONAKTIEBOLAGET L M ERICSSON (PUBL)": "Ericsson",
    "NOKIA": "Nokia", "NOKIA TECHNOLOGIES": "Nokia",
    "APPLE": "Apple", "GOOGLE": "Google", "AMAZON TECHNOLOGIES": "Amazon",
}
_SMALL = {"OF", "AND", "THE", "FOR", "DE", "IN"}


def _title(name: str) -> str:
    """Normal capitals for ALL-CAPS names; short words like NEC, LG, GM stay as they are."""
    if name != name.upper():
        return name
    out = []
    for n, w in enumerate(name.split()):
        if w in _SMALL and n:
            out.append(w.lower())
        elif len(w.strip("().,&")) <= 3:
            out.append(w)
        else:
            out.append(w.capitalize() if w.isalpha() else w[0] + w[1:].lower())
    return " ".join(out)


def short_name(org: str) -> str:
    """'Microsoft Corporation' -> 'Microsoft'; 'SONY GROUP CORPORATION' -> 'Sony'; 'HITACHI, LTD.' -> 'Hitachi'."""
    name = " ".join(org.split())
    base = _SUFFIX.sub("", name).strip(" ,")
    base = re.sub(r",\s*l\.p\.$", "", base, flags=re.I).strip(" ,")
    return ALIAS.get(base.upper()) or ALIAS.get(name.upper()) or _title(base or name)


def stage(granted: str, lapsed: str) -> str:
    yrs = (date.fromisoformat(lapsed) - date.fromisoformat(granted)).days / 365.25
    return STAGES[0] if yrs < 5.5 else STAGES[1] if yrs < 9.5 else STAGES[2]


def read_lapsed(path: Path) -> tuple[dict[int, str], tuple[int, int]]:
    """Lapsed patents in the window -> renewal stage, and the window as a patent-number range."""
    lapsed, lo, hi = {}, None, None
    with path.open() as f:
        for r in csv.DictReader(f):
            if not r["patent"].isdigit():
                continue
            n, y = int(r["patent"]), int(r["granted"][:4])
            if WINDOW[0] <= y <= WINDOW[1]:
                lapsed[n] = stage(r["granted"], r["lapsed"])
                lo = n if lo is None or n < lo else lo
                hi = n if hi is None or n > hi else hi
    if lo is None:
        raise ValueError(f"{path}: no lapsed patents granted {WINDOW[0]}-{WINDOW[1]}")
    return lapsed, (lo, hi)


def scan_assignees(stream: TextIO, lapsed: dict[int, str], window: tuple[int, int], ideas: set[str]) -> dict:
    """One pass over the assignee table: owners of the site's ideas, plus per-owner counts in the window."""
    reader = csv.DictReader(stream, delimiter="\t")
    need = {"patent_id", "assignee_sequence", "disambig_assignee_organization", "assignee_type"}
    if not need <= set(reader.fieldnames or []):
        raise ValueError(f"assignee table is missing {sorted(need - set(reader.fieldnames or []))}")
    lo, hi = window
    owners: dict[str, dict] = {}
    total: Counter = Counter()
    let_go: Counter = Counter()
    stages: dict[str, Counter] = defaultdict(Counter)
    names: dict[str, Counter] = defaultdict(Counter)
    by_kind_total: Counter = Counter()
    by_kind_lapsed: Counter = Counter()
    for row in reader:
        if row["assignee_sequence"].strip() not in ("0", ""):
            continue  # first-listed owner only
        pid = normalize_patent_number(row["patent_id"])
        org = " ".join((row.get("disambig_assignee_organization") or "").split())
        kind = KIND.get(row["assignee_type"].strip()[-1:], "company" if org else "person")
        if pid in ideas:
            person = " ".join(f'{row.get("disambig_assignee_individual_name_first") or ""} '
                              f'{row.get("disambig_assignee_individual_name_last") or ""}'.split())
            owners[pid] = {"owner": short_name(org) if org else person, "owner_full": org or person, "owner_kind": kind}
        if not pid.isdigit() or not lo <= int(pid) <= hi:
            continue
        n = int(pid)
        by_kind_total[kind] += 1
        if n in lapsed:
            by_kind_lapsed[kind] += 1
        if kind != "company" or not org:
            continue
        key = short_name(org)
        names[key][org] += 1
        total[key] += 1
        if n in lapsed:
            let_go[key] += 1
            stages[key][lapsed[n]] += 1
    window_total = hi - lo + 1
    assigned = sum(by_kind_total.values())
    by_kind_total["inventors"] = max(window_total - assigned, 0)
    by_kind_lapsed["inventors"] = max(len(lapsed) - sum(by_kind_lapsed.values()), 0)
    companies = [{"name": k, "full_name": names[k].most_common(1)[0][0], "patents": total[k], "let_go": let_go[k],
                  "share": let_go[k] / total[k], "stages": {s: stages[k][s] for s in STAGES}}
                 for k in total if total[k] >= 200]
    companies.sort(key=lambda c: (-c["let_go"], c["name"]))
    return {
        "owners": owners,
        "companies": {
            "window": list(WINDOW), "patent_range": [lo, hi], "patents": window_total, "let_go": len(lapsed),
            "by_owner_kind": {k: {"patents": by_kind_total[k], "let_go": by_kind_lapsed[k]}
                              for k in ("company", "inventors", "person", "government") if by_kind_total[k]},
            "stages": {s: sum(1 for v in lapsed.values() if v == s) for s in STAGES},
            "top": companies[:300],
        },
    }
