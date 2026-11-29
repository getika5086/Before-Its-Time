"""P1 Ingest: parse the USPTO maintenance fee events file and find lapsed patents.

Each line holds seven whitespace-separated fields:
    patent_number  application_number  entity(Y/N/M)  filing_date  grant_date  event_date  event_code
Entity: N = large, Y = small, M = micro. Dates are YYYYMMDD. The file is cumulative, so one patent appears on many lines.

A patent is *lapsed* when its latest status event (an expire or reinstate code,
see config/event_codes.json) is an expiry. Non-status events (fee payments,
reminders, entity changes) never change status. If an expiry and a reinstatement
share a date, reinstatement wins: publishing a patent that is still in force is
the worse mistake.
"""

from __future__ import annotations

import io
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable, Iterator, TextIO

ENTITY = {"N": "large", "Y": "small", "M": "micro"}

from .config import EventCodes


@dataclass(frozen=True)
class Event:
    patent: str
    application: str
    entity: str  # large | small | micro
    filed: date
    granted: date
    event_date: date
    code: str


@dataclass(frozen=True)
class LapsedPatent:
    patent: str
    application: str
    filed: date
    granted: date
    lapsed: date
    entity: str


@dataclass
class ParseStats:
    lines: int = 0
    events: int = 0
    malformed: int = 0
    malformed_examples: list[str] = field(default_factory=list)
    codes: Counter = field(default_factory=Counter)


def normalize_patent_number(raw: str) -> str:
    """'04287053' -> '4287053'; 'RE034567' -> 'RE34567'; 'D0400123' -> 'D400123'."""
    s = raw.strip().upper()
    prefix = ""
    while s and s[0].isalpha():
        prefix += s[0]
        s = s[1:]
    digits = s.lstrip("0") or "0"
    return prefix + digits


def is_utility(patent: str) -> bool:
    return patent.isdigit()


def _date(s: str) -> date:
    if len(s) != 8 or not s.isdigit():
        raise ValueError(f"bad date {s!r}")
    return date(int(s[:4]), int(s[4:6]), int(s[6:]))


def parse_line(line: str) -> Event:
    parts = line.split()
    if len(parts) != 7:
        raise ValueError(f"expected 7 fields, got {len(parts)}")
    pat, app, ent, filed, granted, ev_date, code = parts
    if ent not in ENTITY:
        raise ValueError(f"bad entity flag {ent!r}")
    return Event(
        patent=normalize_patent_number(pat),
        application=app,
        entity=ENTITY[ent],
        filed=_date(filed),
        granted=_date(granted),
        event_date=_date(ev_date),
        code=code,
    )


def iter_events(stream: TextIO, stats: ParseStats, max_examples: int = 5) -> Iterator[Event]:
    for line in stream:
        stats.lines += 1
        if not line.strip():
            continue
        try:
            ev = parse_line(line)
        except ValueError as exc:
            stats.malformed += 1
            if len(stats.malformed_examples) < max_examples:
                stats.malformed_examples.append(f"line {stats.lines}: {exc}: {line.rstrip()[:80]}")
            continue
        stats.events += 1
        stats.codes[ev.code] += 1
        yield ev


def open_text(path: Path) -> TextIO:
    """Open a plain or .zip maintenance fee file as text."""
    if path.suffix.lower() == ".zip":
        import zipfile

        zf = zipfile.ZipFile(path)
        # The zip also carries MaintFeeEventsDesc_*.txt (the code list); skip it.
        names = [n for n in zf.namelist()
                 if n.lower().endswith(".txt") and "desc" not in Path(n).name.lower()]
        if len(names) != 1:
            raise ValueError(f"{path}: expected one .txt inside the zip, found {names}")
        return io.TextIOWrapper(zf.open(names[0]), encoding="ascii", errors="replace")
    return path.open(encoding="ascii", errors="replace")


def find_lapsed(events: Iterable[Event], codes: EventCodes) -> dict[str, LapsedPatent]:
    """Return patents whose latest status event is an expiry, keyed by patent number."""
    # patent -> (event_date, rank, event); rank makes reinstate beat expire on the same date
    latest: dict[str, tuple[date, int, Event]] = {}
    for ev in events:
        role = codes.role(ev.code)
        if role == "other":
            continue
        key = (ev.event_date, 1 if role == "reinstate" else 0)
        cur = latest.get(ev.patent)
        if cur is None or key > cur[:2]:
            latest[ev.patent] = (*key, ev)
    out = {}
    for patent, (_, _, ev) in latest.items():
        if codes.role(ev.code) == "expire":
            out[patent] = LapsedPatent(
                patent=patent,
                application=ev.application,
                filed=ev.filed,
                granted=ev.granted,
                lapsed=ev.event_date,
                entity=ev.entity,
            )
    return out
