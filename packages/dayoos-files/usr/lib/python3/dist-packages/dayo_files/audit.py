"""File/storage audit log (Phase 26, §15/§17).

Records actions Dayo performed (copy/move/delete/trash/
restore, archive create/extract, chmod, disk plans and
guarded applies, cleanup deletions). Paths and sizes
only — never file contents, never credentials (network
location passwords are not accepted here at all).
"""

import json
import re
import time
from pathlib import Path

from . import config as _cfg

_SECRET_RE = re.compile(
    r"(password|passwd|psk|secret|token|private[-_ ]?key"
    r"|credentials?)", re.IGNORECASE)


def scrub(text):
    text = str(text or "")
    if _SECRET_RE.search(text):
        text = re.sub(
            r"(password|passwd|psk|secret|token|"
            r"private[-_ ]?key|credentials?)\s*[:=]?\s*\S*",
            "[redacted]", text, flags=re.IGNORECASE)
    return text[:300]


def record(event, detail="", **meta):
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                            time.gmtime()),
        "event": event, "detail": scrub(detail),
    }
    for key, value in meta.items():
        if _SECRET_RE.search(key):
            continue
        entry[key] = value
    path = _cfg.data_home() / "files-audit.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def read(limit=100):
    path = _cfg.data_home() / "files-audit.jsonl"
    if not path.is_file():
        return []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return list(reversed(out))


def remember_recent(path, state=None):
    """Track recently used *files* (not searches)."""
    state = state or _cfg.load_state()
    recent = [str(path)] + [p for p in
                            state.get("recent_files") or []
                            if p != str(path)]
    state["recent_files"] = recent[:int(
        state.get("recent_limit") or 30)]
    _cfg.save_state(state)
    return state["recent_files"]
