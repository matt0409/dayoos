"""Dayo Diagnostics Center backend (Phase 19).

Real log access only:
- journalctl queries (this boot / previous boots / user journal)
  with severity, since/until and free-text filters;
- kernel ring buffer (dmesg) when permitted;
- failed units, boot analytics (delegates to Performance
  Center), package state, crash directory listing.
Filtering happens client-side over bounded output so the
GUI never blocks on unbounded journals.

Redaction is applied to *exports* (and to anything leaving
the machine through the Dayo AI handoff): passwords, tokens,
emails, private-IP-ish strings, and home-directory paths are
masked by default. The on-screen raw view is the user's own
log on their own machine.
"""

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from .tasks import _default_runner

_SEVERITY = {
    "emerg": 0, "alert": 1, "crit": 2, "err": 3, "warning": 4,
    "notice": 5, "info": 6, "debug": 7,
}


class DiagnosticError(Exception):
    pass


def _journalctl_available():
    return shutil.which("journalctl") is not None


def _parse_journal_lines(lines):
    out = []
    for raw in lines:
        parts = raw.split(None, 2)
        if len(parts) < 3:
            continue
        stamp, unit, message = parts[0], parts[1], parts[2]
        out.append({"timestamp": stamp, "unit": unit,
                    "message": message.strip(), "raw": raw})
    return out


def query_journal(*, boot=None, priority=None, since=None,
                  until=None, grep=None, user=False,
                  limit=500, runner=None):
    """Query the journal with bounded output.

    boot: None (this boot), -1, -2... (previous), "all".
    priority: emerg..debug name or 0..7 (inverted internally
    for journalctl -p: we pass the syslog ceiling).
    """
    if not _journalctl_available():
        return {"available": False,
                "detail": "journalctl not found on this system",
                "entries": []}
    run = runner or _default_runner
    argv = ["journalctl", "--no-pager", "-o", "short-iso",
            "-n", str(max(50, min(limit, 5000)))]
    if boot is not None and boot != "all":
        argv.append(f"-b{boot if int(boot) == 0 else boot}")
        # -b0 = current, -b-1 = previous; int() render keeps sign
    if user:
        argv.append("--user")
    if since:
        argv += ["--since", since]
    if until:
        argv += ["--until", until]
    if priority is not None:
        if isinstance(priority, str) and priority not in _SEVERITY:
            raise DiagnosticError(
                f"unknown priority {priority!r} "
                f"(use one of {sorted(_SEVERITY)})")
        argv += ["-p", str(priority)]
    rc, out, err = run(argv)
    if rc != 0:
        return {"available": False,
                "detail": (err or out or "journalctl failed")
                          [:500],
                "entries": []}
    entries = _parse_journal_lines(out.splitlines())
    if grep:
        needle = grep.lower()
        entries = [e for e in entries
                   if needle in e["message"].lower()
                   or needle in e["unit"].lower()]
    return {"available": True, "entries": entries,
            "count": len(entries), "argv": argv,
            "detail": f"{len(entries)} entries"}


def failed_units(runner=None):
    if not shutil.which("systemctl"):
        return {"available": False, "units": [],
                "detail": "systemctl not found"}
    run = runner or _default_runner
    rc, out, err = run(["systemctl", "--failed", "--no-pager",
                        "--plain", "--no-legend"])
    units = []
    if rc == 0:
        for line in out.splitlines():
            parts = line.split()
            if parts:
                units.append(parts[0])
    return {"available": rc == 0, "units": units,
            "count": len(units), "detail": err[:200]}


def kernel_log(runner=None, limit_lines=500):
    if not shutil.which("dmesg"):
        return {"available": False, "entries": [],
                "detail": "dmesg not found"}
    run = runner or _default_runner
    rc, out, err = run(["dmesg", "--ctime"])
    if rc != 0:
        return {"available": False, "entries": [],
                "detail": (err or "dmesg needs permission on "
                                  "this system")[:300]}
    lines = [l for l in out.splitlines() if l.strip()]
    return {"available": True,
            "entries": [{"message": l} for l in
                        lines[-limit_lines:]],
            "count": min(len(lines), limit_lines)}


def package_diagnostics(runner=None):
    run = runner or _default_runner
    out_info = {"available": shutil.which("dpkg") is not None}
    if out_info["available"]:
        rc, out, err = run(["dpkg", "--audit"])
        out_info.update({
            "audit_clean": rc == 0 and not out.strip(),
            "audit_output": out[:2000],
        })
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_updates import engine as upd  # noqa: PLC0415
        out_info["updates"] = upd.overview()
    except Exception as exc:  # noqa: BLE001
        out_info["updates_error"] = str(exc)
    return out_info


def boot_diagnostics(runner=None):
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_perf import engine as perf  # noqa: PLC0415
        return {"available": True,
                "boot": perf.boot_analysis(runner=runner)}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "detail": str(exc)}


# ------------------------------------------------------------------ #
# Explanations for common error patterns (local, deterministic).

_EXPLANATIONS = [
    (r"failed to start .*\.service",
     "A systemd service failed to start. Open Diagnostics → "
     "Failed services for the unit, then read its journal "
     "for the root cause (missing config, port in use, "
     "device not ready)."),
    (r"oom-killer|out of memory|killed process",
     "The kernel OOM killer terminated a process because "
     "memory ran out. Close memory-heavy apps, check for a "
     "runaway process, or add swap."),
    (r"i/o error|buffer i/o error",
     "Disk I/O errors — the storage device or cable may be "
     "failing. Back up immediately and check SMART health "
     "in Storage Health."),
    (r"io error.*ext4|ext4-fs error",
     "Filesystem errors on an ext4 volume. Back up, then "
     "run a filesystem check from the recovery boot (never "
     "on the mounted root)."),
    (r"segfault|segmentation fault",
     "An application crashed (segfault). The crash report "
     "in Crash Reporting has the details; update or "
     "reinstall the app if it repeats."),
    (r"firmware.*fail|failed to load.*firmware|missing firmware",
     "A device driver could not load its firmware. Install "
     "the firmware package for your hardware (linux-"
     "firmware) or disconnect/reconnect the device."),
    (r"dependency|depends on|broken packages|dpkg: error",
     "Package dependency problem. The Update Center's "
     "package repair (dpkg --configure -a + apt-get -f "
     "install) fixes most interrupted-update states."),
    (r"entered emergency mode|emergency\.target",
     "The system entered emergency mode — usually a "
     "filesystem that could not be mounted (often "
     "/etc/fstab referencing a missing disk). Boot the "
     "recovery entry and check fstab/mounts."),
    (r"network.*unreachable|no route to host|temporary "
     r"failure in name resolution",
     "Network problem: link down or DNS failing. Check "
     "Settings → Connections; Diagnostics → Network shows "
     "interface state."),
    (r"btrfs.*error|btrfs:.*(corrupt|error)",
     "Btrfs reported errors (often device problems). Run "
     "'btrfs filesystem usage' and a scrub from a terminal "
     "in the recovery environment; back up first."),
]


def explain(message):
    if not message:
        return None
    low = message.lower()
    for pattern, text in _EXPLANATIONS:
        if re.search(pattern, low):
            return text
    return None


def explain_entries(entries):
    out = []
    for entry in entries or []:
        text = explain(entry.get("message", ""))
        if text:
            out.append({**entry, "explanation": text})
    return out


# ------------------------------------------------------------------ #
# Redaction (exports / AI handoff). Default-on, conservative.

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+"
                       r"\.[A-Za-z]{2,}")
_TOKEN_RE = re.compile(
    r"(?i)\b(api[_-]?key|password|passwd|secret|token|"
    r"authorization)\b\s*[:=]\s*\S+")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+\S+")
_HOME_RE = re.compile(r"/home/[A-Za-z0-9._-]+")
_PRIVATE_IP_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")
_HOSTNAME_RE = re.compile(r"\bhostname[=:\s]\s*\S+", re.I)


def redact_text(text):
    if not text:
        return text
    out = _TOKEN_RE.sub(r"\1=[REDACTED]", text)
    out = _BEARER_RE.sub("Bearer [REDACTED]", out)
    out = _EMAIL_RE.sub("[EMAIL]", out)
    out = _HOME_RE.sub("/home/[USER]", out)
    out = _PRIVATE_IP_RE.sub("[PRIVATE-IP]", out)
    out = _HOSTNAME_RE.sub("hostname=[REDACTED]", out)
    return out


def redact_entries(entries):
    redacted = []
    for entry in entries or []:
        copy = dict(entry)
        for key in ("message", "raw", "unit"):
            if copy.get(key):
                copy[key] = redact_text(str(copy[key]))
        redacted.append(copy)
    return redacted


def build_report(*, include_kernel=False, since=None,
                 runner=None, redact=True):
    """Exportable diagnostics bundle (JSON-serialisable).

    Redaction is on by default — exports are meant to be
    shareable; raw logs never leave the machine through
    this function unredacted unless the caller opts out
    explicitly (and the GUI warns before doing so).
    """
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                      time.gmtime()),
        "hostname_redacted": redact,
        "journal_errors": query_journal(
            priority="err", since=since, limit=300,
            runner=runner),
        "failed_units": failed_units(runner=runner),
        "packages": package_diagnostics(runner=runner),
        "boot": boot_diagnostics(runner=runner),
    }
    if include_kernel:
        report["kernel_log"] = kernel_log(runner=runner)
    # Explanations computed on the raw text, applied after.
    report["explanations"] = explain_entries(
        report["journal_errors"].get("entries", []))
    if redact:
        report["journal_errors"]["entries"] = redact_entries(
            report["journal_errors"]["entries"])
        if "kernel_log" in report:
            report["kernel_log"]["entries"] = redact_entries(
                report["kernel_log"]["entries"])
        report["explanations"] = redact_entries(
            report["explanations"])
    return report


def export_report(path, **kwargs):
    report = build_report(**kwargs)
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2, default=str)
                    + "\n")
    return {"path": str(dest), "redacted": report.get(
        "hostname_redacted", True),
            "bytes": dest.stat().st_size}
