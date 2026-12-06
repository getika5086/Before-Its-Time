"""Plain-language titles and one-line descriptions (BRD P9), written by the free
local model during the build. Cached per patent; the site falls back to the
official title when a patent has no plain title."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .judge import ROOT, JudgeConfig, OllamaClient

PROMPT_VERSION = "plain-v1"
SCHEMA = {
    "type": "object",
    "properties": {"plain_title": {"type": "string"}, "one_line": {"type": "string"}},
    "required": ["plain_title", "one_line"],
}


def first_sentence(text: str, limit: int = 240) -> str:
    text = " ".join((text or "").split())
    for end in (". ", "; "):
        i = text.find(end)
        if 0 < i < limit:
            return text[: i + 1].rstrip(";") + ("" if end == ". " else ".")
    return text[:limit].rsplit(" ", 1)[0] + ("…" if len(text) > limit else "")


def clean(out: dict, title: str) -> dict:
    """Keep model wording only if it looks sane; otherwise fall back to the title."""
    pt = " ".join(str(out.get("plain_title", "")).split()).rstrip(".")
    ol = " ".join(str(out.get("one_line", "")).split())
    if not (2 <= len(pt.split()) <= 12) or len(pt) > 90:
        pt = ""
    if pt and pt[0].islower():
        pt = pt[0].upper() + pt[1:]
    if len(ol.split()) > 45 or len(ol) < 15:
        ol = ""
    if ol and not ol.endswith("."):
        ol += "."
    return {"plain_title": pt, "one_line": ol}


def plain_for(client, cfg: JudgeConfig, cache_dir: Path, patent: str, title: str, abstract: str) -> dict:
    prompt = (ROOT / "prompts" / f"{PROMPT_VERSION}.md").read_text()
    user = f"Official title: {title}\nAbstract: {abstract or '(missing)'}"
    h = hashlib.sha256(user.encode()).hexdigest()[:16]
    cp = cache_dir / cfg.digest[:12] / PROMPT_VERSION / f"{patent}-{h}.json"
    if cp.exists():
        return json.loads(cp.read_text())
    try:
        out = clean(client.chat_json(cfg.model, prompt, user, SCHEMA, cfg.temperature, cfg.seed), title)
    except Exception:
        return {"plain_title": "", "one_line": ""}
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(out))
    return out


def run_plain(client: OllamaClient, cfg: JudgeConfig, cache_dir: Path, patents: list[str],
              titles: dict[str, str], abstracts: dict[str, str], progress=None) -> dict[str, dict]:
    out = {}
    for i, p in enumerate(patents, 1):
        out[p] = plain_for(client, cfg, cache_dir, p, titles.get(p, ""), abstracts.get(p, ""))
        if progress:
            progress(i, len(patents))
    return out
