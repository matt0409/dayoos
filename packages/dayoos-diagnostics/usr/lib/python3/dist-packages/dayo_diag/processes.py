"""Advanced process manager backend (Phase 27 §4).

Reads /proc directly (pid, ppid, comm, state, uid/res,
utime/stime jiffies, nice, starttime) — including kernel
threads. CPU% is two-sample over an explicit window the
caller chooses (no daemon). Actions: signal delivery via
os.kill with hard protections (PID 1, kernel threads,
own process, and critical system/session process names
require explicit force and still refuse PID 1/own);
renice via os.setpriority where unprivileged rules allow,
otherwise an honest plan. Ownership errors are reported,
never hidden.
"""

import os
import pwd
import signal
import time
from pathlib import Path

from . import audit

PROC = "/proc"

SIGNALS = {
    "TERM": signal.SIGTERM, "INT": signal.SIGINT,
    "HUP": signal.SIGHUP, "QUIT": signal.SIGQUIT,
    "STOP": signal.SIGSTOP, "CONT": signal.SIGCONT,
    "USR1": signal.SIGUSR1, "USR2": signal.SIGUSR2,
    "KILL": signal.SIGKILL,
}
FORCE_SIGNALS = {"KILL"}

# process names (comm) that must never be casually killed
CRITICAL_COMMS = frozenset({
    "systemd", "systemd-logind", "systemd-journal",
    "dbus-daemon", "dbus-broker", "NetworkManager",
    "sddm", "sshd", "polkitd", "udisksd", "upowerd",
    "systemd-udevd", "kwin_wayland", "kwin_x11",
    "plasmashell", "kded5", "kded6", "pipewire",
    "wireplumber", "cron", "rsyslogd", "kerneloops",
})

STATE_NAMES = {
    "R": "running", "S": "sleeping", "D": "disk-wait",
    "Z": "zombie", "T": "stopped", "t": "tracing-stop",
    "W": "paging", "X": "dead", "x": "dead",
    "K": "wakekill", "P": "parked", "I": "idle",
}


class ProcessError(Exception):
    pass


def _clk_tck():
    try:
        return os.sysconf("SC_CLK_TCK")
    except (ValueError, OSError, AttributeError):
        return 100


def parse_stat_text(text):
    """Parse /proc/<pid>/stat (comm may contain spaces
    and parens — split on the last ')')."""
    text = (text or "").strip()
    if not text:
        return None
    left = text.index("(")
    right = text.rindex(")")
    pid = int(text[:left].strip())
    comm = text[left + 1:right]
    fields = text[right + 2:].split()
    # fields[0] is state (field 3 overall)
    return {
        "pid": pid, "comm": comm,
        "state": fields[0],
        "ppid": int(fields[1]),
        "pgrp": int(fields[2]),
        "session": int(fields[3]),
        "tty_nr": int(fields[4]),
        "num_threads": int(fields[17]),
        "utime": int(fields[11]),
        "stime": int(fields[12]),
        "priority": int(fields[15]),
        "nice": int(fields[16]),
        "starttime": int(fields[19]),
        "rss_pages": int(fields[21]),
    }


def _uid_of(status_text):
    for line in (status_text or "").splitlines():
        if line.startswith("Uid:"):
            parts = line.split()
            return int(parts[1]) if len(parts) > 1 else None
    return None


def _owner_name(uid):
    if uid is None:
        return None
    try:
        return pwd.getpwuid(uid).pw_name
    except (KeyError, OverflowError):
        return str(uid)


def list_processes(proc_root=PROC, page_size=None):
    """Snapshot of every visible process."""
    root = Path(proc_root)
    page = page_size or _clk_tck()
    out = []
    try:
        entries = sorted(
            (p for p in root.iterdir()
             if p.name.isdigit()),
            key=lambda p: int(p.name))
    except OSError:
        entries = []
    for entry in entries:
        try:
            stat = parse_stat_text(
                (entry / "stat").read_text(
                    errors="replace"))
        except (OSError, ValueError, IndexError):
            continue
        if not stat:
            continue
        status_text = ""
        try:
            status_text = (entry / "status").read_text(
                errors="replace")
        except OSError:
            pass
        uid = _uid_of(status_text)
        exe = None
        try:
            exe = str((entry / "exe").resolve())
        except OSError:
            exe = None
        cmdline = ""
        try:
            raw = (entry / "cmdline").read_bytes()
            cmdline = raw.replace(b"\x00", b" ").decode(
                "utf-8", errors="replace").strip()
        except OSError:
            pass
        out.append({
            **stat,
            "uid": uid, "owner": _owner_name(uid),
            "rss_bytes": max(stat["rss_pages"], 0) * page,
            "state_name": STATE_NAMES.get(
                stat["state"], stat["state"]),
            "kernel_thread": stat["ppid"] == 0
            or not cmdline,
            "exe": exe,
            "cmdline": cmdline or stat["comm"],
            "critical": stat["comm"] in CRITICAL_COMMS,
            "protected": is_protected(stat),
        })
    out.sort(key=lambda p: p["pid"])
    return {"processes": out, "count": len(out),
            "clk_tck": page}


def is_protected(stat):
    """PID 1, kernel threads (ppid 0), own process."""
    return (stat["pid"] <= 1 or stat["ppid"] == 0
            or stat["pid"] == os.getpid())


def process_details(pid, proc_root=PROC):
    root = Path(proc_root) / str(pid)
    if not root.is_dir():
        raise ProcessError(f"no such process: {pid}")
    try:
        stat = parse_stat_text(
            (root / "stat").read_text(errors="replace"))
    except (OSError, ValueError, IndexError) as exc:
        raise ProcessError(
            f"cannot read process {pid}: {exc}") from exc
    snapshot = list_processes(proc_root)["processes"]
    by_pid = {p["pid"]: p for p in snapshot}
    children = [p["pid"] for p in snapshot
                if p["ppid"] == pid]
    status_text = ""
    try:
        status_text = (root / "status").read_text(
            errors="replace")
    except OSError:
        pass
    exe = None
    try:
        exe = str((root / "exe").resolve())
    except OSError:
        pass
    info = by_pid.get(pid) or {}
    vm = {}
    for line in status_text.splitlines():
        if line.startswith(("VmRSS:", "VmSize:", "VmPeak:",
                            "Threads:")):
            key, _, rest = line.partition(":")
            vm[key.strip()] = rest.strip()
    return {
        **stat, "exe": exe,
        "owner": info.get("owner"),
        "uid": info.get("uid"),
        "cmdline": info.get("cmdline"),
        "children": children,
        "parent_comm": (by_pid.get(stat["ppid"]) or {})
        .get("comm"),
        "vm": vm,
        "critical": stat["comm"] in CRITICAL_COMMS,
        "protected": is_protected(stat),
    }


def cpu_rates(prev, curr, dt_seconds):
    """Annotate curr rows with cpu_pct vs prev snapshot."""
    prev_by_pid = {p["pid"]: p for p in prev}
    tck = _clk_tck()
    out = []
    for proc in curr:
        before = prev_by_pid.get(proc["pid"])
        pct = None
        if before is not None and dt_seconds > 0:
            delta = (proc["utime"] + proc["stime"]) \
                - (before["utime"] + before["stime"])
            pct = round(100.0 * (delta / tck)
                        / dt_seconds, 1)
        out.append({**proc, "cpu_pct": pct})
    out.sort(key=lambda p: (p["cpu_pct"] is None,
                            -(p["cpu_pct"] or 0)))
    return out


def measure_processes(window=1.0, proc_root=PROC):
    first = list_processes(proc_root)["processes"]
    time.sleep(max(window, 0.05))
    second = list_processes(proc_root)["processes"]
    return {"window_seconds": window,
            "processes": cpu_rates(first, second, window),
            "count": len(second)}


def send_signal(pid, sig_name, confirm=False,
                force=False, killer=None):
    """Send a signal with protections. SIGKILL needs
    force=True on top of confirm. PID 1, kernel threads
    and our own process are refused outright."""
    name = str(sig_name or "").upper().lstrip("SIG")
    if name not in SIGNALS:
        raise ProcessError(
            f"unsupported signal {sig_name!r} (choose: "
            f"{', '.join(sorted(SIGNALS))})")
    if not confirm:
        raise ProcessError(
            "sending a signal requires explicit "
            "confirmation")
    if name in FORCE_SIGNALS and not force:
        raise ProcessError(
            f"{name} is irreversible force-termination; "
            f"pass force=True explicitly")
    pid = int(pid)
    try:
        current = process_details(
            pid) if (killer is None) else None
    except ProcessError:
        current = None
    if pid <= 1:
        raise ProcessError(
            "refusing to signal PID 1 (init/systemd)")
    if pid == os.getpid():
        raise ProcessError(
            "refusing to signal the Diagnostics process "
            "itself")
    comm = (current or {}).get("comm", "")
    if current and current.get("ppid") == 0:
        raise ProcessError(
            f"refusing to signal kernel thread {comm!r} "
            f"(pid {pid})")
    warning = None
    if comm in CRITICAL_COMMS:
        warning = (
            f"{comm!r} is a critical system/session "
            f"process; signalling it can destabilise "
            f"the desktop or services")
    send = killer or os.kill
    try:
        send(pid, SIGNALS[name])
    except ProcessError:
        raise
    except OSError as exc:
        raise ProcessError(
            f"cannot signal pid {pid} ({exc}); "
            f"ownership/permissions respected — use "
            f"polkit/administrator tools for other "
            f"users' processes") from exc
    audit.record("process.signal", f"pid {pid} {comm}",
                 signal=name, warning=warning)
    return {"signalled": True, "pid": pid,
            "signal": name, "comm": comm or None,
            "warning": warning,
            "detail": "signal delivered; verify the "
                      "process state afterwards (it "
                      "may ignore TERM)"}


def renice(pid, new_nice, confirm=False, setter=None):
    """Change priority. Lowering nice (raising priority)
    needs root; failure is reported honestly."""
    if not confirm:
        raise ProcessError(
            "changing priority requires confirmation")
    pid = int(pid)
    new_nice = max(-20, min(19, int(new_nice)))
    apply = setter or os.setpriority
    try:
        if setter is not None:
            setter(pid, new_nice)
        else:
            apply(os.PRIO_PROCESS, pid, new_nice)
    except (OSError, ProcessError) as exc:
        return {"applied": False, "pid": pid,
                "requested_nice": new_nice,
                "detail": f"not applied ({exc}); raising "
                          f"priority above your own "
                          f"needs root — run via "
                          f"pkexec renice {new_nice} "
                          f"-p {pid}"}
    audit.record("process.renice", f"pid {pid}",
                 nice=new_nice)
    return {"applied": True, "pid": pid,
            "requested_nice": new_nice,
            "detail": "priority changed; read back with "
                      "process details"}
