"""Constraint registry (P6), curve comparison (P7) and readiness (P8).

All deterministic code, no AI. A constraint is matched to a curve by plain
keyword rules over the quoted sentence, the judge's "what was limited" note and
the patent title; anything that matches no rule is "not checkable yet".
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .config import CONFIG_DIR


@dataclass(frozen=True)
class Curve:
    id: str
    meta: dict
    points: dict[int, float]

    @property
    def direction(self) -> str:
        return self.meta["direction"]

    @property
    def first_year(self) -> int:
        return min(self.points)

    @property
    def latest_year(self) -> int:
        return max(self.points)

    def value_at(self, year: int) -> float | None:
        """Log-scale interpolation between data years; None outside the data (never extrapolated)."""
        if year in self.points:
            return self.points[year]
        if year < self.first_year or year > self.latest_year:
            return None
        lo = max(y for y in self.points if y < year)
        hi = min(y for y in self.points if y > year)
        a, b = math.log(self.points[lo]), math.log(self.points[hi])
        return math.exp(a + (b - a) * (year - lo) / (hi - lo))


@dataclass(frozen=True)
class Registry:
    version: str
    ready_now: float
    getting_closer: float
    curves: dict[str, Curve]


def load_registry(path: Path | None = None) -> Registry:
    raw = json.loads((path or CONFIG_DIR / "curves.json").read_text())
    curves = {
        cid: Curve(cid, {k: v for k, v in c.items() if k != "points"}, {int(y): float(v) for y, v in c["points"].items()})
        for cid, c in raw["curves"].items()
    }
    return Registry(raw["version"], float(raw["ready_now_factor"]), float(raw["getting_closer_factor"]), curves)


# --- P6: match a constraint to a curve ------------------------------------------

_RX = {
    "solar": re.compile(r"\b(solar|photovoltaic|pv (cells?|modules?|panels?|arrays?))\b"),
    "battery": re.compile(r"\b(batter(y|ies)|rechargeable|lithium)\b"),
    "memory": re.compile(r"\b(memory|memories|ram|dram|sram|cache|buffer)\b"),
    "disk": re.compile(r"\b(storage|disk|disks|hard drives?|storage space|database size)\b"),
    "wireless": re.compile(r"\b(bandwidth|data rates?|throughput|transmission (rate|speed)s?|wireless|cellular|radio link|airtime|wwan|wlan)\b"),
    "wireless_ctx": re.compile(r"\b(wireless|mobile|cellular|radio|wwan|wlan|gsm|cdma|lte|3g|4g)\b"),
    "compute": re.compile(r"\b(computation(al(ly)?)?|compute|computing|processing (power|time|requirements?|load|resources)|processors?|cpu|calculations?)\b"),
    "power": re.compile(r"\b(power consumption|power[- ]hungry|consum\w* (a lot of |more |much |large amounts of |significant )?(power|energy|current)|energy consumption|power dissipation|power draw|drain\w*)\b"),
    "electronics": re.compile(r"\b(circuits?|circuitry|chips?|components?|electronics?|processors?|integrated)\b"),
}
_ENERGY_CLASSES = {"H01M", "H02J", "H02S"}


def match_curve(ctype: str, sentence: str, what: str, title: str, cls: str) -> str | None:
    text = f"{sentence} {what} {title}".lower()
    near = f"{sentence} {what}".lower()  # the limit itself, without the title
    has = lambda k, t=text: bool(_RX[k].search(t))  # noqa: E731
    if has("solar"):
        return "solar_pv_module_usd_per_w"
    if has("battery", near) or (cls == "H01M" and has("battery")):
        return "battery_li_ion_usd_per_kwh" if ctype == "cost" else "battery_li_ion_wh_per_kg"
    if ctype in ("storage", "cost", "size_weight") and has("memory", near):
        return "memory_dram_usd_per_gb"
    if ctype in ("storage", "cost") and has("disk", near):
        return "storage_disk_usd_per_gb"
    if has("wireless", near) and (ctype == "connectivity" or cls in ("H04W", "G01S") or has("wireless_ctx")):
        return "mobile_peak_mbps"
    if ctype == "compute" or (ctype == "cost" and has("compute", near)):
        return "compute_usd_per_gflops"
    if ctype == "energy" and cls not in _ENERGY_CLASSES and has("power", near):
        return "compute_per_kwh_index"
    if ctype == "size_weight" and has("electronics", near):
        return "transistors_per_chip"
    return None


# --- P7: compare then and now ----------------------------------------------------

def compare(reg: Registry, curve_id: str | None, baseline_year: int) -> dict:
    if not curve_id:
        return {"curve_id": None, "checkable": False, "why_not": "no public data for this kind of limit yet"}
    c = reg.curves[curve_id]
    base = c.value_at(baseline_year)
    if base is None:
        return {"curve_id": curve_id, "checkable": False,
                "why_not": f"our data for this starts in {c.first_year}, after the patent was filed"}
    latest = c.points[c.latest_year]
    factor = base / latest if c.direction == "down" else latest / base
    return {
        "curve_id": curve_id, "checkable": True,
        "baseline_year": baseline_year, "baseline_value": base,
        "latest_year": c.latest_year, "latest_value": latest,
        "factor": factor, "cleared": factor >= reg.ready_now,
    }


# --- P8: readiness ----------------------------------------------------------------

READINESS = {
    "ready": ("Ready now", "What held it back has clearly changed: at least 10 times better."),
    "closer": ("Getting closer", "It has changed, but by less than 10 times."),
    "unknown": ("Too early to tell", "We can't measure it yet, or it has barely changed."),
}


def readiness(reg: Registry, factor: float | None) -> str:
    if factor is None or factor < reg.getting_closer:
        return "unknown"
    return "ready" if factor >= reg.ready_now else "closer"


def times(n: float) -> str:
    """Plain 'about N times' number: 3.4, 18, 120, 1,200, 2.4 million."""
    if n < 10:
        return f"{n:.1f}".rstrip("0").rstrip(".")
    if n < 100:
        return f"{round(n):,}"
    if n < 1_000_000:
        mag = 10 ** (len(str(int(n))) - 2)
        return f"{int(round(n / mag) * mag):,}"
    m = n / 1_000_000
    return f"{m:.1f}".rstrip("0").rstrip(".") + " million" if m < 1000 else f"{m / 1000:.1f}".rstrip("0").rstrip(".") + " billion"
