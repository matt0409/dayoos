"""System Log Center backend (Phase 27 §6).

Sources: systemd journal via structured `journalctl`
argv (priority/unit/since/boot/grep filters), kernel
ring buffer via `dmesg`, and /var/log files as a
fallback. Entries are parsed into
{timestamp, priority, unit/source, message}; error
grouping normalizes digits/hex/paths so recurring
failures collapse into one counted group. Redaction
delegates to Maintenance's redact_text when importable
(local equivalent otherwise). Nothing is uploaded;
exports are preview-first (reports module).
"""

import re
import sys
from pathlib import Path

from . import proc as _proc

PRIORITIES = ("emerg", "alert", "crit", "err", "warning",
              "notice", "info", "debug")
PRIORITY_RANK = {name: idx for idx, name in
                 enumerate(PRIORITIES)}
LOG_DIR = "/var/log"


class LogError(Exception):
    pass


def _lazy_redact(text):
    here = Path(__file__).resolve()
    cand = sys.path
    try:
        from dayo_maint.diagnostics import redact_text
        return redact_text(text)
    except Exception:  # noqa: BLE001
        dev = here.parents[6] / "dayoos-maintenance" \
            / "usr" / "lib" / "python3" \
            / "dist-packages"
        if (dev / "dayo_maint").is_dir() \
                and str(dev) not in cand:
            sys.path.insert(0, str(dev))
            try:
                from dayo_maint.diagnostics import \
                    redact_text
                return redact_text(text)
            except Exception:  # noqa: BLE001
                pass
    return _redact_local(text)


_SECRET_RE = re.compile(
    r"(password|passwd|psk|secret|token|api[-_]?key|"
    r"private[-_ ]?key|credentials?)\s*[:=]\s*\S+",
    re.IGNORECASE)


def _redact_local(text):
    return _SECRET_RE.sub(r"\1=[redacted]", str(text))


def redact(text):
    return _lazy_redact(text)


def journal_argv(priority=None, unit=None, since=None,
                 boot=None, grep=None, lines=200,
                 tool="journalctl"):
    argv = [tool, "--no-pager", "--output=short-iso",
            "-n", str(max(1, min(int(lines or 200),
                                 5000)))]
    if priority:
        if priority.lower() not in PRIORITY_RANK:
            raise LogError(
                f"invalid priority {priority!r}")
        argv += ["-p", priority.lower()]
    if unit:
        argv += ["-u", str(unit)]
    if since:
        argv += ["--since", str(since)]
    if boot is not None:
        argv.append("-b" if boot is True
                    else f"-b{boot}")
    if grep:
        argv += ["--grep", str(grep)]
    return argv


_LINE_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}T\S+)\s+(\S+)\s+"
    r"([A-Za-z0-9_.@:\-]+)(?:\[(\d+)\])?:\s?(.*)$")


def parse_journal_line(line):
    m = _LINE_RE.match(line or "")
    if m:
        return {"timestamp": m.group(1),
                "host": m.group(2),
                "unit": m.group(3),
                "pid": int(m.group(4)) if m.group(4)
                else None,
                "message": m.group(5),
                "source": "journal"}
    return {"timestamp": None, "host": None,
            "unit": None, "pid": None,
            "message": (line or "").rstrip("\n"),
            "source": "journal"}


def severity_of(message, priority_hint=None):
    """Best-effort severity when the journal short
    format carries no priority (we re-derive from
    keywords; callers keep the raw text)."""
    if priority_hint in PRIORITY_RANK:
        return priority_hint
    low = (message or "").lower()
    if "panic" in low or "kernel bug" in low:
        return "crit"
    if "failed" in low or "error" in low \
            or "segfault" in low:
        return "err"
    if "warning" in low or "warn" in low:
        return "warning"
    return "info"


def query_journal(priority=None, unit=None, since=None,
                  boot=None, grep=None, lines=200,
                  runner=None):
    tool = _proc.which("journalctl")
    if not tool and runner is None:
        return {"available": False, "entries": [],
                "detail": "journalctl not present; "
                          "use /var/log fallback"}
    argv = journal_argv(priority, unit, since, boot,
                        grep, lines, tool or "journalctl")
    try:
        rc, out, err = _proc.run(argv, timeout=60,
                                 runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "entries": [],
                "detail": str(exc)}
    if rc != 0:
        return {"available": False, "entries": [],
                "detail": (err or out).strip()[:300]}
    entries = []
    for line in out.splitlines():
        if line.startswith("Hint:") or \
                "--output" in line:
            continue
        entry = parse_journal_line(line)
        entry["severity"] = severity_of(
            entry["message"])
        entries.append(entry)
    return {"available": True, "entries": entries,
            "count": len(entries),
            "argv": argv[:2] + ["..."],
            "detail": None}


def kernel_log(limit=300, runner=None):
    tool = _proc.which("dmesg")
    if not tool and runner is None:
        return {"available": False, "entries": [],
                "detail": "dmesg not present"}
    try:
        rc, out, err = _proc.run(
            [tool or "dmesg", "--ctime"], timeout=30,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "entries": [],
                "detail": str(exc)}
    if rc != 0:
        return {"available": False, "entries": [],
                "detail": (err or out).strip()[:300]
                or "dmesg unreadable (needs dmesg_restrict "
                   "off or group membership)"}
    entries = []
    line_re = re.compile(r"^\[(.+?)\]\s+(.*)$")
    for line in out.splitlines()[-max(1, limit):]:
        m = line_re.match(line)
        message = m.group(2) if m else line
        entries.append({
            "timestamp": m.group(1) if m else None,
            "host": None, "unit": "kernel",
            "pid": None, "message": message,
            "severity": severity_of(message),
            "source": "dmesg"})
    return {"available": True, "entries": entries,
            "count": len(entries), "detail": None}


def log_files(log_dir=LOG_DIR):
    base = Path(log_dir)
    out = []
    if not base.is_dir():
        return {"available": False, "files": [],
                "detail": f"{log_dir} absent"}
    for entry in sorted(base.iterdir()):
        if entry.is_file() and not entry.name.endswith(
                (".gz", ".xz", ".bz2")):
            try:
                size = entry.stat().st_size
            except OSError:
                size = None
            out.append({"path": str(entry),
                        "name": entry.name,
                        "size_bytes": size})
    return {"available": True, "files": out,
            "detail": None}


def read_log_tail(path, lines=200):
    p = Path(path)
    if not p.is_file():
        raise LogError(f"no such log file: {path}")
    try:
        text = p.read_text(errors="replace")
    except OSError as exc:
        raise LogError(
            f"cannot read {path} ({exc}); permissions "
            f"respected — journalctl or administrator "
            f"tools may be needed") from exc
    entries = []
    for line in text.splitlines()[-max(1, lines):]:
        entries.append({
            "timestamp": None, "host": None,
            "unit": p.name, "pid": None,
            "message": line,
            "severity": severity_of(line),
            "source": "file"})
    return {"available": True,
            "path": str(p), "entries": entries,
            "count": len(entries)}


def _normalize(message):
    text = re.sub(r"0x[0-9a-fA-F]+", "0xN", message or "")
    text = re.sub(r"\d+", "N", text)
    text = re.sub(r"/\S+", "/PATH", text)
    return text.strip()[:160]


def group_entries(entries, severity=None):
    """Collapse recurring messages into counted groups."""
    groups = {}
    for entry in entries or []:
        if severity and entry.get("severity") \
                != severity:
            continue
        key = (entry.get("unit") or "?",
               _normalize(entry.get("message", "")))
        group = groups.setdefault(key, {
            "unit": key[0],
            "pattern": key[1],
            "severity": entry.get("severity"),
            "count": 0,
            "first": entry.get("timestamp"),
            "last": entry.get("timestamp"),
            "example": entry.get("message", "")[:200]})
        group["count"] += 1
        if entry.get("timestamp"):
            group["last"] = entry["timestamp"]
    ordered = sorted(groups.values(),
                     key=lambda g: -g["count"])
    return {"groups": ordered[:100],
            "total_groups": len(groups),
            "total_entries": sum(g["count"]
                                 for g in ordered)}
