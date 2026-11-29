"""P4 Pre-screen: cheap keyword filter for stated-constraint language.

Pure code, no AI. Splits text into sentences and records every sentence that
matches a constraint pattern (config/prescreen.json). A patent passes when at
least one sentence matches a *scored* type (cost, energy, compute, storage,
size/weight, connectivity); "general_limit" hits alone don't pass, because
they can't be checked against a curve.

The matched sentences are kept verbatim: they are the evidence a reviewer (or
the later extract step) looks at first.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import CONFIG_DIR

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")


@dataclass(frozen=True)
class Hit:
    type: str
    sentence: str


@dataclass
class ScreenResult:
    patent: str
    hits: list[Hit] = field(default_factory=list)
    passed: bool = False

    @property
    def types(self) -> list[str]:
        return sorted({h.type for h in self.hits})

    @property
    def score(self) -> int:
        """Distinct scored types matched, then number of matching sentences (capped)."""
        return len(self.types) * 100 + min(len(self.hits), 99)


@dataclass(frozen=True)
class PrescreenConfig:
    version: str
    patterns: dict[str, list[re.Pattern]]
    scored: frozenset[str]


def load_prescreen(path: Path | None = None) -> PrescreenConfig:
    raw = json.loads((path or CONFIG_DIR / "prescreen.json").read_text())
    patterns = {t: [re.compile(p, re.IGNORECASE) for p in ps] for t, ps in raw["types"].items()}
    scored = frozenset(raw["scored_types"])
    unknown = scored - set(patterns)
    if unknown:
        raise ValueError(f"scored_types not defined: {sorted(unknown)}")
    return PrescreenConfig(raw["version"], patterns, scored)


def sentences(text: str) -> list[str]:
    flat = " ".join(text.split())
    return [s for s in _SENTENCE.split(flat) if s]


def screen(patent: str, text: str, cfg: PrescreenConfig, max_sentence: int = 600) -> ScreenResult:
    res = ScreenResult(patent)
    for s in sentences(text):
        if len(s) > max_sentence:  # run-on OCR blobs and tables, not prose
            continue
        for t, pats in cfg.patterns.items():
            if any(p.search(s) for p in pats):
                res.hits.append(Hit(t, s))
    res.passed = any(h.type in cfg.scored for h in res.hits)
    return res
