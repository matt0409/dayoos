"""Crash detection and reporting for Dayo OS (Phase 19).

Sources, all local and read-only:
- systemd-coredump (`coredumpctl`) when installed;
- /var/lib/systemd/coredump and ~/.local/share/... dumps
  as *file listings* (metadata only — dumps are never
  uploaded or read into reports);
- journal segfault lines (kernel messages) as fallback
  evidence;
- apport-style /var/crash when present (Ubuntu only;
  Debian ships neither by default — reported honestly).

We never collect passwords, messages, or unrelated user
files: crash entries carry program names, timestamps and
signals only. Export produces the same redacted shape.
"""

import json
import re
import shutil
import time
from pathlib import Path

from .tasks import _default_runner

_COREDUMP_DIRS = (
    "/var/lib/systemd/coredump",
    "/var/crash",
)
_USER_COREDUMP_DIRS = (
    Path.home() / ".local" / "share" / "coredump",  # placeholder
)


def _coredumpctl_available():
    return shutil.which("coredumpctl") is not None


def _parse_coredumpctl_list(text):
    entries = []
    for line in (text or "").splitlines():
        parts = line.split()
        # coredumpctl list columns: TIME PID UID GID SIG COREFILE
        # EXE SIZE — exe is the path we keep, rest is metadata.
        exe = None
        for token in parts:
            if token.startswith("/") and "/" in token[1:]:
                exe = token
        if exe:
            entries.append({"source": "coredumpctl",
                            "program": Path(exe).name,
                            "program_path": exe,
                            "raw_time": parts[0] if parts else "",
                            "signal": next(
                                (t for t in parts
                                 if t.startswith("SIG")), "")})
    return entries


def coredump_entries(runner=None):
    if not _coredumpctl_available():
        return {"available": False, "tool": "coredumpctl",
                "detail": "systemd-coredump not installed "
                          "(enable the systemd-coredump "
                          "package to collect core dumps)",
                "entries": []}
    run = runner or _default_runner
    rc, out, err = run(["coredumpctl", "list", "--no-pager"])
    if rc != 0:
        return {"available": False, "tool": "coredumpctl",
                "detail": (err or "coredumpctl failed")[:300],
                "entries": []}
    return {"available": True, "tool": "coredumpctl",
            "entries": _parse_coredumpctl_list(out)}


def coredump_file_entries():
    """Metadata-only listing of core files (names+sizes)."""
    entries = []
    dirs = list(_COREDUMP_DIRS)
    user_dir = Path.home() / ".local" / "share" / "coredump"
    dirs.append(str(user_dir))
    for raw in dirs:
        base = Path(raw)
        if not base.is_dir():
            continue
        for path in sorted(base.iterdir()):
            try:
                st = path.stat()
            except OSError:
                continue
            entries.append({
                "source": "coredump-file",
                "path": str(path),
                "size_bytes": st.st_size,
                "modified": time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ",
                    time.gmtime(st.st_mtime)),
                "program": path.name.split(".")[0].split("-")[0]
                           or path.name,
            })
    return {"available": bool(entries), "entries": entries,
            "dirs_checked": dirs}


_SEGFAULT_RE = re.compile(
    r"(\S+)\[\d+\]:\s*segfault|segfault at .* in (\S+)")


def journal_crash_entries(runner=None, limit=200):
    """Fallback: kernel segfault lines from the journal."""
    if not shutil.which("journalctl"):
        return {"available": False, "entries": [],
                "detail": "journalctl not found"}
    run = runner or _default_runner
    rc, out, err = run(
        ["journalctl", "--no-pager", "-o", "short-iso",
         "-g", "segfault", "-n", str(limit)])
    if rc != 0:
        return {"available": False, "entries": [],
                "detail": (err or "journal query failed")[:200]}
    entries = []
    for line in out.splitlines():
        m = _SEGFAULT_RE.search(line)
        program = (m.group(1) or m.group(2)) if m else ""
        parts = line.split(None, 2)
        entries.append({
            "source": "journal",
            "program": program or "unknown",
            "timestamp": parts[0] if parts else "",
            "message": line.strip()[:300],
        })
    return {"available": True, "entries": entries}


def apport_status():
    paths = ["/var/crash", "/usr/share/apport"]
    present = [p for p in paths if Path(p).exists()]
    return {"available": bool(present),
            "paths": present,
            "detail": ("apport-style crash files present"
                       if present else
                       "apport not present (Debian default: "
                       "no apport; systemd-coredump/journal "
                       "are the crash sources)")}


def collect(runner=None):
    dumps = coredump_entries(runner=runner)
    files = coredump_file_entries()
    journal = journal_crash_entries(runner=runner)
    entries = (dumps.get("entries", [])
               + files.get("entries", [])
               + journal.get("entries", []))
    # Repeated-failure summary by program.
    repeated = {}
    for entry in entries:
        name = entry.get("program") or "unknown"
        repeated[name] = repeated.get(name, 0) + 1
    repeated = {k: v for k, v in repeated.items() if v > 1}
    return {
        "available": bool(entries),
        "count": len(entries),
        "entries": entries,
        "repeated": repeated,
        "sources": {
            "coredumpctl": dumps,
            "coredump_files": files,
            "journal": journal,
            "apport": apport_status(),
        },
        "detail": (f"{len(entries)} crash record(s)"
                   if entries else
                   "no crash records found (coredumpctl "
                   "absent or no crashes recorded)"),
    }


def suggestions(program):
    return [
        f"Update {program} (Dayo App Center / Update Center).",
        f"Reinstall {program} if it crashes every launch.",
        "Check Diagnostics for storage errors that can "
        "corrupt app data.",
        "Launch from a terminal to see its own error output: "
        f"{program} 2>&1 | head",
    ]


def export_crashes(path, runner=None):
    """Redacted, metadata-only crash export."""
    from . import diagnostics as _diag
    report = collect(runner=runner)
    safe = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                      time.gmtime()),
        "count": report["count"],
        "repeated": report["repeated"],
        "entries": _diag.redact_entries(report["entries"]),
        "note": "Core dump contents are never included; "
                "only program names, timestamps and sizes.",
    }
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(safe, indent=2) + "\n")
    return {"path": str(dest), "bytes": dest.stat().st_size}
