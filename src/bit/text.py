"""P3 Enrich: read PatentsView text tables and check text quality.

Tables (tab-separated, quoted, with a header; read straight from the .zip):
    g_patent                 patent_id, patent_date, patent_title, ...
    g_patent_abstract        patent_id, patent_abstract
    g_detail_desc_text_YYYY  patent_id, description_text, ...   (one file per grant year)

Column names are found by role rather than hard-coded, so a renamed column
fails loudly instead of silently returning empty text.
"""

from __future__ import annotations

import csv
import io
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, TextIO

from .maintfee import normalize_patent_number

TEXT_COLUMNS = {
    "title": ("patent_title",),
    "abstract": ("patent_abstract", "abstract"),
    "description": ("description_text", "detail_desc_text", "description"),
}


def open_table(path: Path) -> TextIO:
    if path.suffix.lower() == ".zip":
        zf = zipfile.ZipFile(path)
        names = [n for n in zf.namelist() if n.lower().endswith((".tsv", ".txt", ".csv"))]
        if len(names) != 1:
            raise ValueError(f"{path}: expected one table inside the zip, found {names}")
        return io.TextIOWrapper(zf.open(names[0]), encoding="utf-8", errors="replace", newline="")
    return path.open(encoding="utf-8", errors="replace", newline="")


def iter_text(stream: TextIO, kind: str, only: set[str] | None = None) -> Iterator[tuple[str, str]]:
    """Yield (patent_id, text) for one text column, optionally only for `only` patents."""
    csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
    reader = csv.DictReader(stream, delimiter="\t")
    fields = reader.fieldnames or []
    col = next((c for c in TEXT_COLUMNS[kind] if c in fields), None)
    if "patent_id" not in fields or col is None:
        raise ValueError(f"table has no patent_id/{kind} column; columns are {fields}")
    for row in reader:
        pid = normalize_patent_number(row["patent_id"])
        if only is None or pid in only:
            yield pid, row[col] or ""


def load_text(path: Path, kind: str, only: set[str] | None = None) -> dict[str, str]:
    with open_table(path) as f:
        return dict(iter_text(f, kind, only))


# --- text quality (BRD: Source text quality) ---------------------------------

_WORD = re.compile(r"[A-Za-z]+(?:'[a-z]+)?")
_TOKEN = re.compile(r"\S+")
_HYPHEN_BREAK = re.compile(r"[a-z]-\s+[a-z]")
# Tokens that look odd but are normal patent text, not OCR damage:
#   numbers (12.5, 3/4), hyphenated or slashed terms (CO2-removal, I/O),
#   reference numerals glued to words in PatentsView text (member120, portion30of),
#   figure and part labels (5A, X2), abbreviations (e.g, i.e), and math symbols.
_CLEAN_OTHER = re.compile(
    r"[\d.,%/-]+"
    r"|[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)+"
    r"|[A-Za-z]+\d+[A-Za-z]*"
    r"|\d+[A-Za-z]{1,2}"
    r"|(?:[A-Za-z]\.)+[A-Za-z]?"
    r"|[=<>+×÷±≤≥°~*]"
)


@dataclass(frozen=True)
class Quality:
    ok: bool
    reason: str
    chars: int
    clean_token_ratio: float  # share of tokens that are plain words / numbers / punctuation
    hyphen_breaks: int


def text_quality(text: str, min_chars: int = 2000, min_clean_ratio: float = 0.85) -> Quality:
    """Cheap OCR-damage check. No dictionary: a token counts as clean if, after
    stripping surrounding punctuation, it is a word, a number or empty."""
    text = text or ""
    tokens = _TOKEN.findall(text)
    clean = 0
    for t in tokens:
        core = t.strip(".,;:()[]\"'!?")
        if not core or _WORD.fullmatch(core) or _CLEAN_OTHER.fullmatch(core):
            clean += 1
    ratio = clean / len(tokens) if tokens else 0.0
    breaks = len(_HYPHEN_BREAK.findall(text))
    if len(text) < min_chars:
        return Quality(False, f"description shorter than {min_chars} characters", len(text), ratio, breaks)
    if ratio < min_clean_ratio:
        return Quality(False, f"only {ratio:.0%} clean tokens (likely OCR damage)", len(text), ratio, breaks)
    return Quality(True, "", len(text), ratio, breaks)
