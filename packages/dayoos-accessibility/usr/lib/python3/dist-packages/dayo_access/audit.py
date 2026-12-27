"""Accessibility audit log (Phase 23, §16).

Append-only JSONL recording setting applies, profile
switches/imports, screen-reader and speech actions,
dictation runs (counts only — never transcript content),
and refusals. Secret-shaped keys are scrubbed
defensively, mirroring Phases 21/22.
"""

import json
import time
from pathlib import Path

from . import config as _cfg

_SECRET_MARKERS = ("token", "password", "secret", "passwd",
                   "authorization", "credential", "transcript",
                   "recording_path")


def _scrub(value):
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()
                if not any(m in str(k).lower()
                           for m in _SECRET_MARKERS)}
    if isinstance(value, (list, tuple)):
        return [_scrub(v) for v in value]
    return value


def audit_path():
    return _cfg.data_home() / "accessibility-audit.jsonl"


def record(event, detail="", **meta):
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                            time.gmtime()),
        "event": event, "detail": str(detail)[:300],
    }
    entry.update(_scrub(meta))
    path = audit_path()
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def read(limit=100):
    path = audit_path()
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
