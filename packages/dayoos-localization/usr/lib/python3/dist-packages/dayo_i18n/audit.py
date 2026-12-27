"""Localization audit log (Phase 24, §15).

Records language/region/timezone/keyboard changes and
pack installs/removals. Preferences only — never text
the user translated, dictated, or typed.
"""

import json
import time
from pathlib import Path

from . import config as _cfg


def audit_path():
    return _cfg.data_home() / "localization-audit.jsonl"


def record(event, detail="", **meta):
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                            time.gmtime()),
        "event": event, "detail": str(detail)[:300],
    }
    entry.update(meta)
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
