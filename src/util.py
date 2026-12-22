"""Small shared helpers: jsonl io, path resolution, stable hashing."""

import hashlib
import json
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve_path(p, root=None) -> Path:
    p = Path(p)
    return p if p.is_absolute() else (root or repo_root()) / p


def read_jsonl(path):
    path = Path(path)
    rows = []
    if not path.exists():
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def stable_hash(s) -> int:
    return int(hashlib.sha256(str(s).encode("utf-8")).hexdigest()[:8], 16)
