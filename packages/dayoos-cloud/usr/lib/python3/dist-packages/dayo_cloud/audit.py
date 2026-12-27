"""Cloud audit log (§13): append-only JSONL of cloud actions.

Every sign-in/out, device change, sync run, sharing event,
privacy toggle, and remote-access decision lands here with
a timestamp. Secrets are never logged (callers pass event
names and summaries, never tokens).
"""

import json
import time
from pathlib import Path

from . import config as _cfg


def _path():
    return _cfg.data_home() / "cloud-audit.jsonl"


def record(event, detail="", **fields):
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                            time.gmtime()),
        "event": event, "detail": str(detail)[:500],
        **fields,
    }
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def read(limit=100):
    path = _path()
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
