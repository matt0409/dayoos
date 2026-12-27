"""Virtualization audit log (Phase 29).

Records VM/container/sandbox lifecycle actions,
network exposure confirmations and backups with
names/counts only — secret-shaped keys dropped, text
scrubbed (env values, tokens, passwords never logged).
"""

import json
import re
import time
from pathlib import Path

from . import config as _cfg

_SECRET_RE = re.compile(
    r"(password|passwd|psk|secret|token|private[-_ ]?key"
    r"|credentials?|api[-_ ]?key)", re.IGNORECASE)


def scrub(text):
    text = str(text or "")
    if _SECRET_RE.search(text):
        text = re.sub(
            r"(password|passwd|psk|secret|token|"
            r"private[-_ ]?key|credentials?|"
            r"api[-_ ]?key)\s*[:=]?\s*\S*",
            "[redacted]", text, flags=re.IGNORECASE)
    return text[:300]


def record(event, detail="", **meta):
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z",
                            time.gmtime()),
        "event": event, "detail": scrub(detail),
    }
    for key, value in meta.items():
        if _SECRET_RE.search(key):
            continue
        entry[key] = value
    path = _cfg.data_home() / "virtual-audit.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def read(limit=100):
    path = _cfg.data_home() / "virtual-audit.jsonl"
    if not path.is_file():
        return []
    try:
        lines = path.read_text(errors="replace") \
            .splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return list(reversed(out))
