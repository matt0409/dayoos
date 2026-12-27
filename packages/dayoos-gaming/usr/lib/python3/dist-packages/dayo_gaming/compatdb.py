"""Gaming compatibility database for Dayo OS (Phase 18).

Two clearly separated sources — never blended silently:

1. **Local entries** (``~/.local/share/dayoos-gaming/compat.json``):
   results of Dayo OS testing or the user's own notes. Labels
   come from the fixed Dayo enum below; the user may only pick
   from it.
2. **ProtonDB community reports** (optional, opt-in network):
   fetched from the public ProtonDB summary API, cached with a
   TTL, rate-limited, and ALWAYS labelled as community data
   with its fetch date — never presented as Dayo OS testing.

Labels: Verified / Playable / Working with adjustments /
Experimental / Unsupported / Not tested. Anti-cheat, DRM,
external launchers and kernel-level protections can make
otherwise-listed games fail; entries carry a `problems` field
for exactly that honesty.
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import config as _cfg

LABELS = ("Verified", "Playable", "Working with adjustments",
          "Experimental", "Unsupported", "Not tested")

_TIER_TO_LABEL = {
    "platinum": "Verified",
    "gold": "Playable",
    "silver": "Working with adjustments",
    "bronze": "Experimental",
    "busted": "Unsupported",
}

PROTONDB_ATTRIBUTION = (
    "Community reports via ProtonDB (protondb.com) — not Dayo "
    "OS testing results.")


class CompatError(Exception):
    pass


def validate_label(label):
    if label not in LABELS:
        raise CompatError(
            f"label must be one of {', '.join(LABELS)}; got {label!r}")
    return label


def _db_path():
    return _cfg.data_home() / "compat.json"


def _cache_path():
    return _cfg.data_home() / "protondb-cache.json"


def _load_json(path, default):
    try:
        data = json.loads(Path(path).read_text())
        return data
    except Exception:  # noqa: BLE001
        return default


def _save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


# ------------------------------------------------------------------ #
# Local (Dayo-tested / user) entries

def list_local_entries():
    data = _load_json(_db_path(), [])
    return data if isinstance(data, list) else []


def find_local_entry(name=None, appid=None):
    entries = list_local_entries()
    if appid:
        for entry in entries:
            if str(entry.get("appid") or "") == str(appid):
                return entry
    if name:
        needle = name.lower()
        for entry in entries:
            if needle in (entry.get("name") or "").lower():
                return entry
    return None


def upsert_local_entry(name, label, *, appid=None, source="user",
                       runtime="", graphics_api="", problems="",
                       suggested_config="", notes=""):
    validate_label(label)
    if source not in ("dayo-test", "user"):
        raise CompatError(
            "local entries must be sourced 'dayo-test' or 'user'; "
            "ProtonDB data is fetched, never hand-copied in here")
    if not name:
        raise CompatError("game name is required")
    entries = list_local_entries()
    stamp = time.strftime("%Y-%m-%d", time.gmtime())
    entry = {
        "name": name, "appid": str(appid) if appid else "",
        "label": label, "source": source, "runtime": runtime,
        "graphics_api": graphics_api, "problems": problems,
        "suggested_config": suggested_config, "notes": notes,
        "last_verified": stamp,
    }
    for i, existing in enumerate(entries):
        if existing.get("name") == name:
            entries[i] = entry
            break
    else:
        entries.append(entry)
    _save_json(_db_path(), entries)
    return entry


def remove_local_entry(name):
    entries = list_local_entries()
    kept = [e for e in entries if e.get("name") != name]
    if len(kept) == len(entries):
        return False
    _save_json(_db_path(), kept)
    return True


# ------------------------------------------------------------------ #
# ProtonDB community client (opt-in, cached, throttled)

def tier_to_label(tier):
    return _TIER_TO_LABEL.get((tier or "").strip().lower(),
                              "Not tested")


def parse_protondb_summary(payload):
    if not isinstance(payload, dict):
        return None
    tier = str(payload.get("tier") or "")
    return {
        "tier": tier,
        "label": tier_to_label(tier),
        "score": payload.get("score"),
        "total_reports": payload.get("total"),
        "confidence": payload.get("confidence"),
        "source": "protondb",
        "attribution": PROTONDB_ATTRIBUTION,
    }


def _load_cache():
    data = _load_json(_cache_path(), {})
    return data if isinstance(data, dict) else {}


def protondb_lookup(appid, *, base_url, ttl_hours=168,
                    now=None, opener=None):
    """Fetch (or serve from cache) a ProtonDB summary.

    Returns dict with `stale` flag, or None when unavailable.
    Cache entries: {appid: {fetched_at_epoch, summary}}.
    """
    now = time.time() if now is None else now
    cache = _load_cache()
    cached = cache.get(str(appid))
    if cached and (now - cached.get("fetched_at", 0)) < ttl_hours * 3600:
        return {**cached["summary"], "stale": False,
                "fetched_at": cached["fetched_at"]}
    url = f"{base_url.rstrip('/')}/api/v1/reports/summary/{appid}.json"
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(url, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - network/HTTP failures -> stale/None
        if cached:
            return {**cached["summary"], "stale": True,
                    "fetched_at": cached["fetched_at"]}
        return None
    summary = parse_protondb_summary(payload)
    if summary is None:
        return None
    cache[str(appid)] = {"fetched_at": now, "summary": summary}
    _save_json(_cache_path(), cache)
    return {**summary, "stale": False, "fetched_at": now}


# ------------------------------------------------------------------ #

def compat_for(name=None, appid=None, config=None, now=None,
               opener=None):
    """Resolve compatibility: local Dayo/user entry first, then
    (only when enabled in config) ProtonDB community data.
    Always reports provenance; absence = 'Not tested'."""
    local = find_local_entry(name=name, appid=appid)
    if local:
        return {**local, "provenance": (
            "Dayo OS testing" if local.get("source") == "dayo-test"
            else "User note (local database)")}
    cfg = (config or _cfg.load_config()).get("protondb", {}) or {}
    if appid and cfg.get("enabled"):
        summary = protondb_lookup(
            appid, base_url=cfg.get(
                "base_url", "https://www.protondb.com"),
            ttl_hours=cfg.get("cache_ttl_hours", 168), now=now,
            opener=opener)
        if summary:
            return {
                "name": name or "",
                "appid": str(appid),
                "label": summary["label"],
                "source": "protondb",
                "provenance": PROTONDB_ATTRIBUTION,
                "protondb_tier": summary["tier"],
                "problems": ("Anti-cheat/DRM components in some "
                             "titles still block play despite a "
                             "good Proton tier — check the game's "
                             "ProtonDB page."),
                "last_verified": summary.get("fetched_at"),
                "stale": summary.get("stale", False),
                "total_reports": summary.get("total_reports"),
            }
    return {
        "name": name or "", "appid": str(appid) if appid else "",
        "label": "Not tested", "source": "none",
        "provenance": ("Not in the local database and ProtonDB "
                       "lookup is disabled or unavailable."),
        "problems": ("Dayo OS has not tested this title. "
                     "Anti-cheat, DRM and external launchers can "
                     "prevent play even when Proton runs."),
    }
