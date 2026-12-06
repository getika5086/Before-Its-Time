"""G2 Grounding: every quote must appear in the source text after a fixed,
published normalization (BRD G2). No fuzzy matching beyond this.

Normalization, applied to both quote and source:
  1. Unicode NFKC
  2. fold curly quotes and dashes to ASCII
  3. rejoin hyphenated line breaks ("con- troller" -> "controller")
  4. split reference numerals glued to words ("member120is" -> "member 120 is"),
     a quirk of PatentsView text
  5. collapse whitespace, lowercase
"""

from __future__ import annotations

import re
import unicodedata

_FOLD = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-", "−": "-",
    " ": " ",
})
_HYPHEN_BREAK = re.compile(r"([a-z])-\s+([a-z])")
_GLUED = re.compile(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z]{2,})")
_SPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").translate(_FOLD)
    t = _HYPHEN_BREAK.sub(r"\1\2", t)
    t = _GLUED.sub(" ", t)
    return _SPACE.sub(" ", t).strip().lower()


def grounded(quote: str, source_normalized: str) -> bool:
    q = normalize(quote)
    return bool(q) and q in source_normalized
