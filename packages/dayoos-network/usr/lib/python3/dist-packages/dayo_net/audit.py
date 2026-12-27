"""Network audit + action history (Phase 25, §15).

Records configuration actions we performed (connection
changes, DNS/proxy/firewall ops, hotspot, diagnostics
runs) with timestamps. Secrets are never recorded: Wi-Fi
and proxy passwords, VPN credentials and packet content
are excluded by construction (callers pass scrubbed
details; `scrub()` drops known secret keys defensively).
History is the user's own action log, stored per-user.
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


def _append(name, entry):
    path = _cfg.data_home() / name
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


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
    return _append("network-audit.jsonl", entry)


def history(kind, detail="", **meta):
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                            time.gmtime()),
        "kind": kind, "detail": scrub(detail),
    }
    for key, value in meta.items():
        if _SECRET_RE.search(key):
            continue
        entry[key] = value
    return _append("network-history.jsonl", entry)


def _read(name, limit=100):
    path = _cfg.data_home() / name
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


def read_audit(limit=100):
    return _read("network-audit.jsonl", limit)


def read_history(limit=100):
    return _read("network-history.jsonl", limit)
