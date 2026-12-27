"""Crash & error analysis (Phase 27 §10).

Delegates collection to Maintenance's crash module
(coredumpctl list + journal crash entries) when
importable — systemd-coredump is the base mechanism;
Dayo installs no competing handler (apport/abrt
evaluated and rejected for the Debian/KDE base).
Fallback: /var/crash file listing + journal pattern
scan. Entries are categorized (segfault, abort,
oom-kill, kernel-panic, service-fail) with safe
troubleshooting suggestions. Nothing is uploaded;
sharing needs explicit user action (Reports).
"""

import re
import sys
from pathlib import Path

from . import logs as _logs

CATEGORIES = (
    ("kernel-panic", ("kernel panic", "call trace",
                      "bug:")),
    ("oom-kill", ("out of memory", "oom-kill",
                  "killed process")),
    ("segfault", ("segfault", "segmentation fault",
                  "signal 11")),
    ("abort", ("assert", "abort", "double free",
               "corruption")),
    ("service-fail", ("failed with result",
                      "main process exited",
                      "status=")),
)


class CrashError(Exception):
    pass


def _lazy_crash_module():
    try:
        import importlib
        return importlib.import_module(
            "dayo_maint.crash")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / "dayoos-maintenance" \
            / "usr" / "lib" / "python3" \
            / "dist-packages"
        if (cand / "dayo_maint").is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    "dayo_maint.crash")
            except Exception:  # noqa: BLE001
                return None
    return None


def categorize(message):
    low = (message or "").lower()
    for name, needles in CATEGORIES:
        if any(n in low for n in needles):
            return name
    return "other"


SUGGESTIONS = {
    "segfault": "The program crashed accessing invalid "
                "memory. Reproduce once, note the exact "
                "action, and update the app; report the "
                "coredump (with consent) to its "
                "developers.",
    "abort": "The program detected corrupted state and "
             "stopped itself. Check recently updated "
             "libraries/apps and disk errors.",
    "oom-kill": "The kernel killed a process for lack "
                "of memory. Close heavy apps, check the "
                "Process Manager memory ranking, and "
                "consider more RAM.",
    "service-fail": "A background service failed to "
                    "start/stay up. Open Services → the "
                    "unit → its journal logs.",
    "kernel-panic": "The kernel hit a fatal internal "
                    "error. Note timestamps, check "
                    "hardware (RAM/heat) and backup "
                    "important data promptly.",
    "other": "Review the message and surrounding log "
             "lines in the Log Center.",
}


def _local_collect(runner=None):
    entries = []
    journal = _logs.query_journal(
        grep="segfault|core-dump|dumped core|"
             "Out of memory|oom-kill|panic",
        lines=200, runner=runner)
    if journal.get("available"):
        for entry in journal["entries"]:
            entries.append({
                "program": entry.get("unit"),
                "message": entry.get("message"),
                "timestamp": entry.get("timestamp"),
                "source": "journal",
                "category": categorize(
                    entry.get("message")),
            })
    crash_dir = Path("/var/crash")
    files = []
    if crash_dir.is_dir():
        files = sorted(str(p) for p in crash_dir.iterdir()
                       if p.is_file())
    return {"entries": entries,
            "crash_files": files,
            "sources": ["journal-pattern",
                        "/var/crash"]}


def collect_crashes(runner=None):
    module = _lazy_crash_module()
    if module is not None:
        try:
            data = module.collect(runner=runner)
        except TypeError:
            try:
                data = module.collect()
            except Exception as exc:  # noqa: BLE001
                data = {"detail": str(exc)}
        except Exception as exc:  # noqa: BLE001
            data = {"detail": str(exc)}
        if isinstance(data, dict) and (
                "entries" in data or "crashes" in data):
            entries = data.get("entries") \
                or data.get("crashes") or []
            normalized = []
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                message = (entry.get("message")
                           or entry.get("reason")
                           or entry.get("signal")
                           or entry.get("program")
                           or "")
                normalized.append({
                    "program": entry.get("program")
                    or entry.get("unit")
                    or entry.get("exe"),
                    "message": message,
                    "timestamp": entry.get("timestamp")
                    or entry.get("time"),
                    "source": "maintenance-crash",
                    "category": entry.get("category")
                    or categorize(str(message)),
                })
            return {"entries": normalized,
                    "count": len(normalized),
                    "via": "dayo_maint.crash.collect",
                    "crash_files": data.get("files")
                    or data.get("crash_files") or []}
    local = _local_collect(runner)
    local["via"] = "local fallback"
    local["count"] = len(local["entries"])
    return local


def analyze(runner=None):
    collected = collect_crashes(runner)
    entries = collected.get("entries") or []
    by_category = {}
    by_program = {}
    for entry in entries:
        by_category[entry["category"]] = \
            by_category.get(entry["category"], 0) + 1
        program = entry.get("program") or "?"
        by_program[program] = \
            by_program.get(program, 0) + 1
    suggestions = {}
    for category in by_category:
        suggestions[category] = SUGGESTIONS.get(
            category, SUGGESTIONS["other"])
    return {
        "entries": entries[:100],
        "count": len(entries),
        "by_category": by_category,
        "by_program": dict(sorted(
            by_program.items(),
            key=lambda kv: -kv[1])[:15]),
        "suggestions": suggestions,
        "via": collected.get("via"),
        "crash_files": collected.get("crash_files")
        or [],
        "note": "crash data is local only; sharing a "
                "report needs your explicit export (no "
                "automatic upload, ever)",
    }
