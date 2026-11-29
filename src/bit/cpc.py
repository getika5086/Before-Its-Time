"""P2 Filter: CPC classes per patent and v1 scope (BRD: Scope for v1).

Reads the PatentsView bulk table g_cpc_current (tab-separated, with a header).
Columns used: patent_id, cpc_sequence, cpc_subclass (or cpc_group as fallback),
cpc_type ("inventive" / "additional").

Rules from the BRD:
- In scope if ANY CPC code (inventive or additional) is in an in-scope class.
- Primary class = the first inventive code by sequence. If a patent has no
  inventive code, the first code by sequence is used and the record is flagged.
"""

from __future__ import annotations

import csv
import io
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, TextIO

from .config import Scope
from .maintfee import LapsedPatent, normalize_patent_number


@dataclass(frozen=True)
class CpcCode:
    sequence: int
    subclass: str
    inventive: bool


@dataclass(frozen=True)
class ScopeResult:
    patent: str
    in_scope: bool
    primary_class: str | None
    primary_is_inventive: bool
    matched_classes: tuple[str, ...]


def open_cpc(path: Path) -> TextIO:
    if path.suffix.lower() == ".zip":
        import zipfile

        zf = zipfile.ZipFile(path)
        names = [n for n in zf.namelist() if n.lower().endswith((".tsv", ".txt", ".csv"))]
        if len(names) != 1:
            raise ValueError(f"{path}: expected one table inside the zip, found {names}")
        return io.TextIOWrapper(zf.open(names[0]), encoding="utf-8", errors="replace", newline="")
    return path.open(encoding="utf-8", errors="replace", newline="")


def load_cpc(stream: TextIO, only: set[str] | None = None) -> dict[str, list[CpcCode]]:
    """Load CPC codes per patent, keeping only patents in `only` if given."""
    csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
    reader = csv.DictReader(stream, delimiter="\t")
    fields = set(reader.fieldnames or [])
    missing = {"patent_id", "cpc_sequence", "cpc_type"} - fields
    if missing or not ({"cpc_subclass", "cpc_group"} & fields):
        raise ValueError(f"CPC table is missing columns: {sorted(missing) or 'cpc_subclass/cpc_group'}")
    out: dict[str, list[CpcCode]] = {}
    for row in reader:
        pid = normalize_patent_number(row["patent_id"])
        if only is not None and pid not in only:
            continue
        sub = (row.get("cpc_subclass") or row.get("cpc_group") or "")[:4].upper()
        if len(sub) != 4:
            continue
        out.setdefault(pid, []).append(
            # Real PatentsView data says "inventional"; accept "inventive" too.
            CpcCode(int(row["cpc_sequence"] or 0), sub, row["cpc_type"].strip().lower().startswith("invent"))
        )
    return out


def classify(patent: str, codes: list[CpcCode], scope: Scope) -> ScopeResult:
    ordered = sorted(codes, key=lambda c: c.sequence)
    inventive = [c for c in ordered if c.inventive]
    primary = (inventive or ordered or [None])[0]
    matched = tuple(sorted({c.subclass for c in ordered if c.subclass in scope.classes}))
    return ScopeResult(
        patent=patent,
        in_scope=bool(matched),
        primary_class=primary.subclass if primary else None,
        primary_is_inventive=bool(inventive),
        matched_classes=matched,
    )


def primary_in_scope_class(result: ScopeResult, scope: Scope) -> str | None:
    """The class used for per-class counts: the primary class if in scope, else the first matched one."""
    if not result.in_scope:
        return None
    if result.primary_class in scope.classes:
        return result.primary_class
    return result.matched_classes[0]


def grant_year_ok(p: LapsedPatent, scope: Scope) -> bool:
    return p.granted.year >= scope.min_grant_year


def scope_all(lapsed: Iterable[LapsedPatent], cpc: dict[str, list[CpcCode]], scope: Scope) -> dict[str, ScopeResult]:
    return {p.patent: classify(p.patent, cpc[p.patent], scope) for p in lapsed if p.patent in cpc}
