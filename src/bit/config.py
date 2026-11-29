"""Load versioned config files from the repository's config/ folder."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"

ROLES = {"expire", "reinstate"}


@dataclass(frozen=True)
class EventCodes:
    version: str
    roles: dict[str, str]  # code -> "expire" | "reinstate"
    descriptions: dict[str, str]
    unconfirmed: frozenset[str]

    def role(self, code: str) -> str:
        return self.roles.get(code, "other")


@dataclass(frozen=True)
class Scope:
    version: str
    min_grant_year: int
    classes: dict[str, str]  # CPC subclass -> public area label


def load_event_codes(path: Path | None = None) -> EventCodes:
    raw = json.loads((path or CONFIG_DIR / "event_codes.json").read_text())
    roles, desc, unconfirmed = {}, {}, set()
    for code, spec in raw["codes"].items():
        if spec["role"] not in ROLES:
            raise ValueError(f"event code {code!r}: unknown role {spec['role']!r}")
        roles[code] = spec["role"]
        desc[code] = spec.get("description", "")
        if not spec.get("confirmed", False):
            unconfirmed.add(code)
    return EventCodes(raw["version"], roles, desc, frozenset(unconfirmed))


def load_scope(path: Path | None = None) -> Scope:
    raw = json.loads((path or CONFIG_DIR / "scope.json").read_text())
    classes = {k.upper(): v for k, v in raw["classes"].items()}
    for k in classes:
        if len(k) != 4:
            raise ValueError(f"scope class {k!r} must be a 4-character CPC subclass")
    return Scope(raw["version"], int(raw["min_grant_year"]), classes)
