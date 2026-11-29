"""Download source files from the USPTO Open Data Portal (ODP) Bulk Datasets API.

Since June 18, 2026, ODP requires a USPTO.gov account; downloads need an ODP API
key. The key is read from the USPTO_API_KEY environment variable, or from a
`.env` file in the repository root (git-ignored). It is never printed or logged.

Products used in v1:
    maintfee -> ptmnfee2   (maintenance fee events; take the newest file)
    cpc      -> pvgpatdis  (PatentsView granted-patent tables; take g_cpc_current)

The response layout of the products endpoint is not pinned here: any object in
the JSON with a `fileDownloadURI` (or `fileDownloadUrl`) is treated as a file.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

API = "https://api.uspto.gov/api/v1/datasets/products/"
ROOT = Path(__file__).resolve().parents[2]

PRODUCTS = {
    "maintfee": {"product": "ptmnfee2", "match": None},
    "cpc": {"product": "pvgpatdis", "match": "g_cpc_current"},
}


@dataclass(frozen=True)
class RemoteFile:
    name: str
    url: str
    size: int | None
    released: str


def api_key() -> str:
    key = os.environ.get("USPTO_API_KEY", "").strip()
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith("USPTO_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key:
        raise SystemExit(
            "No ODP API key found. Set USPTO_API_KEY in your shell or in .env "
            "(see README: Getting an ODP API key)."
        )
    return key


def _get(url: str, key: str):
    req = urllib.request.Request(url, headers={"X-API-KEY": key, "Accept": "application/json"})
    return urllib.request.urlopen(req, timeout=60)


def find_files(obj) -> list[RemoteFile]:
    out = []
    if isinstance(obj, dict):
        url = obj.get("fileDownloadURI") or obj.get("fileDownloadUrl")
        if url:
            size = obj.get("fileSize")
            out.append(RemoteFile(
                name=obj.get("fileName") or Path(urllib.parse.urlparse(url).path).name,
                url=url,
                size=int(size) if isinstance(size, (int, float, str)) and str(size).isdigit() else None,
                released=str(obj.get("fileReleaseDate") or obj.get("fileDataFromDate") or ""),
            ))
        for v in obj.values():
            out += find_files(v)
    elif isinstance(obj, list):
        for v in obj:
            out += find_files(v)
    return out


def list_files(product: str, key: str) -> list[RemoteFile]:
    with _get(API + urllib.parse.quote(product) + "?includeFiles=true", key) as r:
        return find_files(json.load(r))


def pick(files: list[RemoteFile], match: str | None) -> RemoteFile:
    cands = [f for f in files if match is None or f.name.lower().startswith(match)]
    if not cands:
        raise SystemExit(f"No file matching {match!r}. Files: {[f.name for f in files]}")
    return max(cands, key=lambda f: (f.released, f.name))


def download(f: RemoteFile, dest_dir: Path, key: str) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f.name
    part = dest.with_suffix(dest.suffix + ".part")
    with _get(f.url, key) as r, part.open("wb") as out:
        total = f.size or int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r{f.name}: {done / 1e6:,.0f} / {total / 1e6:,.0f} MB", end="", file=sys.stderr)
    print(file=sys.stderr)
    part.rename(dest)
    return dest
