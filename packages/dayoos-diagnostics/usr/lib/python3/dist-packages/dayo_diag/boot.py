"""Boot & startup diagnostics (Phase 27 §7).

Primary source: `systemd-analyze` (time, blame,
critical-chain) when the tool and journal are usable.
Fallback: journal boot-boundary timestamps via
`journalctl --list-boots`/`-b -o short-monotonic` plus
/proc/uptime + btime. Parsers are fixture-proven;
live values appear only when the tools return them.
Recommendations are guidance only — Dayo never disables
startup services automatically.
"""

import re

from . import proc as _proc, sysinfo

SLOW_SERVICE_WARN_S = 30.0


class BootError(Exception):
    pass


def parse_analyze_time(text):
    """Parse `systemd-analyze time` output.

    Real shape:
      Startup finished in 2.567s (kernel) + 1.234s
      (userspace) = 3.801s
    """
    out = {"raw_available": bool(text)}
    m = re.search(
        r"Startup finished in ([\d.]+)(ms|s)\s*\(kernel\)"
        r"\s*\+\s*([\d.]+)(ms|s)\s*\(userspace\)"
        r"\s*=\s*([\d.]+)(ms|s)", text or "")
    if m:
        out["kernel_s"] = _seconds(m.group(1), m.group(2))
        out["userspace_s"] = _seconds(m.group(3),
                                      m.group(4))
        out["total_s"] = _seconds(m.group(5), m.group(6))
    else:
        m2 = re.search(r"total time:\s*([\d.]+)(ms|s)",
                       text or "")
        if m2:
            out["total_s"] = _seconds(m2.group(1),
                                      m2.group(2))
    fw = re.search(r"firmware time:\s*([\d.]+)(ms|s)",
                   text or "")
    if fw:
        out["firmware_s"] = _seconds(fw.group(1),
                                     fw.group(2))
    bl = re.search(r"loader time:\s*([\d.]+)(ms|s)",
                   text or "")
    if bl:
        out["loader_s"] = _seconds(bl.group(1),
                                   bl.group(2))
    return out


def _seconds(value, unit):
    number = float(value)
    return number / 1000.0 if unit == "ms" else number


def parse_blame(text):
    """Parse `systemd-analyze blame` lines:
    '  2.345s unit.service' (plus '-' for inactive)."""
    rows = []
    for line in (text or "").splitlines():
        m = re.match(r"\s*([\d.]+)(ms|s)\s+(\S+)", line)
        if m:
            rows.append({
                "unit": m.group(3),
                "seconds": _seconds(m.group(1),
                                    m.group(2))})
    rows.sort(key=lambda r: -r["seconds"])
    return rows


def parse_critical_chain(text):
    """Extract the chain units from critical-chain
    output (indentation tree with timestamps)."""
    units = []
    for line in (text or "").splitlines():
        m = re.search(r"([\w.@\-]+\.(?:service|target"
                      r"|socket|timer))\s", line)
        if m and m.group(1) not in units:
            units.append(m.group(1))
    return {"units": units, "count": len(units)}


def _run_analyze(args, runner=None):
    tool = _proc.which("systemd-analyze")
    if not tool and runner is None:
        return None, "systemd-analyze not present"
    try:
        rc, out, err = _proc.run(
            [tool or "systemd-analyze", *args],
            timeout=60, runner=runner)
    except _proc.ProcError as exc:
        return None, str(exc)
    if rc != 0:
        return None, (err or out).strip()[:300] \
            or "systemd-analyze failed"
    return out, None


def boot_times(runner=None):
    out, err = _run_analyze(["time"], runner)
    if out is None:
        return {"available": False, "detail": err,
                "fallback": "journal/uptime only"}
    parsed = parse_analyze_time(out)
    parsed["available"] = "total_s" in parsed
    if not parsed["available"]:
        parsed["detail"] = "no timings parsed"
    return parsed


def blame(runner=None, limit=25):
    out, err = _run_analyze(["blame"], runner)
    if out is None:
        return {"available": False, "services": [],
                "detail": err}
    rows = parse_blame(out)
    slow = [r for r in rows
            if r["seconds"] >= SLOW_SERVICE_WARN_S]
    return {"available": True,
            "services": rows[:limit],
            "slow_services": slow,
            "detail": None}


def critical_chain(runner=None):
    out, err = _run_analyze(
        ["critical-chain"], runner)
    if out is None:
        return {"available": False, "units": [],
                "detail": err}
    parsed = parse_critical_chain(out)
    return {"available": True, **parsed,
            "detail": None}


def journal_boot_summary(runner=None):
    """Fallback boot facts from journal list-boots."""
    tool = _proc.which("journalctl")
    if not tool and runner is None:
        return {"available": False,
                "detail": "journalctl not present"}
    try:
        rc, out, err = _proc.run(
            [tool or "journalctl", "--list-boots",
             "--no-pager"], timeout=30,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False,
                "detail": str(exc)}
    if rc != 0:
        return {"available": False,
                "detail": (err or out).strip()[:300]}
    boots = []
    for line in out.splitlines():
        m = re.match(r"\s*(-?\d+)\s+([0-9a-f]{16,})\s+"
                     r"(\S+)\s+(\S+)", line)
        if m:
            boots.append({
                "index": int(m.group(1)),
                "boot_id": m.group(2),
                "first": m.group(3),
                "last": m.group(4)})
    return {"available": bool(boots),
            "boots": boots[-10:],
            "detail": None if boots else
            "no boot entries listed"}


def boot_report(runner=None):
    times = boot_times(runner)
    blame_data = blame(runner)
    chain = critical_chain(runner)
    journal = journal_boot_summary(runner)
    uptime = sysinfo.uptime_info()
    recommendations = []
    for row in blame_data.get("slow_services") or []:
        recommendations.append(
            f"{row['unit']} took {row['seconds']:.1f}s "
            f"to start — review its necessity with "
            f"`systemctl status {row['unit']}` before "
            f"considering disable (Dayo never disables "
            f"automatically)")
    if times.get("available") \
            and times.get("total_s") is not None \
            and times["total_s"] > 60:
        recommendations.append(
            f"Total boot {times['total_s']:.0f}s is "
            f"slow; check blame/critical-chain above "
            f"for the longest pole")
    return {
        "times": times, "blame": blame_data,
        "critical_chain": chain, "journal": journal,
        "uptime": uptime,
        "recommendations": recommendations,
        "note": "measured via systemd-analyze/journal "
                "when available; otherwise uptime only"}
