"""Local-model judge: decides which pre-screen sentences are real "held back"
limits, using a small open model through Ollama on this machine. Free, offline,
nothing billed (BRD revision Nov 29, 2026; replaces the paid P5 extract).

- One call per flagged sentence, with the patent title as context.
- Fixed JSON output (Ollama's `format` with a JSON schema), temperature 0, fixed seed.
- Model pinned by digest; a different copy stops the run.
- Cached on disk by (model digest, prompt version, patent, sentence hash).
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from .config import CONFIG_DIR

ROOT = CONFIG_DIR.parent
TYPES = ["cost", "energy", "compute", "storage", "size_weight", "connectivity", "none"]

SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "verdict": {"type": "string", "enum": ["yes", "no"]},
        "type": {"type": "string", "enum": TYPES},
        "what_was_limited": {"type": "string"},
    },
    "required": ["reason", "verdict", "type", "what_was_limited"],
}

# Pre-screen types, most useful first, for choosing which sentences to judge
# when a patent has more than max_sentences_per_patent.
TYPE_PRIORITY = ["cost", "energy", "compute", "storage", "connectivity", "size_weight", "general_limit"]


@dataclass(frozen=True)
class JudgeConfig:
    url: str
    model: str
    digest: str
    prompt_version: str
    temperature: float
    seed: int
    max_sentences: int
    timeout: int
    prompt: str


def load_judge_config(path: Path | None = None) -> JudgeConfig:
    raw = json.loads((path or CONFIG_DIR / "judge.json").read_text())
    return JudgeConfig(
        url=raw["ollama_url"].rstrip("/"), model=raw["model"], digest=raw["model_digest"],
        prompt_version=raw["prompt_version"], temperature=float(raw["temperature"]), seed=int(raw["seed"]),
        max_sentences=int(raw["max_sentences_per_patent"]), timeout=int(raw["timeout_seconds"]),
        prompt=(ROOT / "prompts" / f"{raw['prompt_version']}.md").read_text(),
    )


class OllamaClient:
    """Minimal client for Ollama's local HTTP API (stdlib only)."""

    def __init__(self, url: str, timeout: int):
        self.url, self.timeout = url, timeout

    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.load(r)

    def digest(self, model: str) -> str | None:
        with urllib.request.urlopen(self.url + "/api/tags", timeout=self.timeout) as r:
            for m in json.load(r).get("models", []):
                if m.get("name") == model:
                    return m.get("digest")
        return None

    def chat_json(self, model: str, system: str, user: str, schema: dict, temperature: float, seed: int) -> dict:
        resp = self._post("/api/chat", {
            "model": model, "stream": False, "format": schema,
            "options": {"temperature": temperature, "seed": seed},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        return json.loads(resp["message"]["content"])


def check_model(client, cfg: JudgeConfig) -> None:
    found = client.digest(cfg.model)
    if found is None:
        raise SystemExit(f"Ollama has no model {cfg.model!r}. Run: ollama pull {cfg.model}")
    if found != cfg.digest:
        raise SystemExit(f"{cfg.model} digest changed ({found[:12]} vs pinned {cfg.digest[:12]}). "
                         "Re-pin in config/judge.json on purpose, then re-run the golden-set check.")


def pick_sentences(hits: list[dict], n: int) -> list[dict]:
    """Up to n distinct sentences, preferring scored types in TYPE_PRIORITY order."""
    seen, out = set(), []
    for h in sorted(hits, key=lambda h: TYPE_PRIORITY.index(h["type"]) if h["type"] in TYPE_PRIORITY else 99):
        if h["sentence"] not in seen:
            seen.add(h["sentence"])
            out.append(h)
    return out[:n]


def _key(cfg: JudgeConfig, patent: str, sentence: str) -> Path:
    h = hashlib.sha256(sentence.encode()).hexdigest()[:16]
    return Path(cfg.digest[:12]) / cfg.prompt_version / f"{patent}-{h}.json"


def judge_sentence(client, cfg: JudgeConfig, cache_dir: Path, patent: str, title: str, sentence: str) -> dict:
    cp = cache_dir / _key(cfg, patent, sentence)
    if cp.exists():
        return {**json.loads(cp.read_text()), "cached": True}
    user = f"Title: {title or '(no title)'}\nSentence: \"{sentence}\""
    t0 = time.monotonic()
    try:
        out = client.chat_json(cfg.model, cfg.prompt, user, SCHEMA, cfg.temperature, cfg.seed)
    except Exception as e:  # network, bad JSON: record, don't cache
        return {"verdict": "error", "type": "none", "what_was_limited": "", "reason": str(e)[:200], "seconds": 0}
    out = {k: out.get(k, "") for k in ("reason", "verdict", "type", "what_was_limited")}
    if out["verdict"] not in ("yes", "no"):
        out["verdict"] = "error"
    out["seconds"] = round(time.monotonic() - t0, 2)
    if out["verdict"] != "error":
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(out))
    return out


def judge_patents(client, cfg: JudgeConfig, cache_dir: Path, candidates: list[dict], titles: dict[str, str],
                  workers: int = 1, progress=None) -> list[dict]:
    """candidates: rows from prescreen_hits.jsonl. Returns one result per patent."""
    jobs = [(c, h) for c in candidates for h in pick_sentences(c["hits"], cfg.max_sentences)]
    done = 0

    def run(job):
        c, h = job
        return c["patent"], h, judge_sentence(client, cfg, cache_dir, c["patent"], titles.get(c["patent"], ""), h["sentence"])

    by_patent: dict[str, list] = {c["patent"]: [] for c in candidates}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for pid, h, verdict in pool.map(run, jobs):
            by_patent[pid].append({"sentence": h["sentence"], "prescreen_type": h["type"], **verdict})
            done += 1
            if progress:
                progress(done, len(jobs))
    out = []
    for c in candidates:
        js = by_patent[c["patent"]]
        out.append({
            "patent": c["patent"], "grant_year": c["grant_year"], "class": c["class"],
            "title": titles.get(c["patent"], ""),
            "passed": any(j["verdict"] == "yes" for j in js),
            "judgments": js,
        })
    return out
