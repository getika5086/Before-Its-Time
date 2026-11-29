"""Source snapshots and run diffs (BRD P1, R4).

A snapshot records a source file's checksum, size, line count and the date it
was added, so a release can point at exactly what it used. The raw file stays
where it is (outside Git); only the manifest is written under data/.
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from .maintfee import LapsedPatent


@dataclass(frozen=True)
class Snapshot:
    source: str
    path: str
    sha256: str
    bytes: int
    lines: int
    added_utc: str


def sha256_and_lines(path: Path, chunk: int = 1 << 20) -> tuple[str, int, int]:
    h, size, lines = hashlib.sha256(), 0, 0
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
            size += len(block)
            lines += block.count(b"\n")
    return h.hexdigest(), size, lines


def record_snapshot(source: str, path: Path, data_dir: Path) -> Snapshot:
    digest, size, lines = sha256_and_lines(path)
    snap = Snapshot(
        source=source,
        path=str(path.resolve()),
        sha256=digest,
        bytes=size,
        lines=lines,
        added_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    out = data_dir / "sources" / source / f"{digest[:12]}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(asdict(snap), indent=2) + "\n")
    return snap


def verify_snapshot(snap: Snapshot) -> bool:
    p = Path(snap.path)
    return p.exists() and sha256_and_lines(p)[0] == snap.sha256


LAPSED_FIELDS = ["patent", "application", "filed", "granted", "lapsed", "entity"]


def write_lapsed(lapsed: dict[str, LapsedPatent], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(LAPSED_FIELDS)
        for pid in sorted(lapsed, key=_sort_key):
            p = lapsed[pid]
            w.writerow([p.patent, p.application, p.filed.isoformat(), p.granted.isoformat(),
                        p.lapsed.isoformat(), p.entity])


def read_lapsed(path: Path) -> dict[str, LapsedPatent]:
    out = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            out[row["patent"]] = LapsedPatent(
                patent=row["patent"],
                application=row["application"],
                filed=date.fromisoformat(row["filed"]),
                granted=date.fromisoformat(row["granted"]),
                lapsed=date.fromisoformat(row["lapsed"]),
                entity=row["entity"],
            )
    return out


@dataclass(frozen=True)
class LapseDiff:
    newly_lapsed: list[str]
    no_longer_lapsed: list[str]  # reinstated, or dropped from the file
    unchanged: int


def diff_lapsed(previous: dict[str, LapsedPatent], current: dict[str, LapsedPatent]) -> LapseDiff:
    prev, cur = set(previous), set(current)
    return LapseDiff(
        newly_lapsed=sorted(cur - prev, key=_sort_key),
        no_longer_lapsed=sorted(prev - cur, key=_sort_key),
        unchanged=len(prev & cur),
    )


def _sort_key(pid: str) -> tuple[str, int]:
    prefix = pid.rstrip("0123456789")
    return prefix, int(pid[len(prefix):] or 0)
