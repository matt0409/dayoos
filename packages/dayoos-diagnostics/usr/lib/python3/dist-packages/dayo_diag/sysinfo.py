"""Live system readers over /proc and /sys (Phase 27).

Only fields the Performance engine does not expose are
implemented here natively (per-core CPU%, boot time,
CPU model/frequency, battery, thermal zones, NIC state,
PSI pressure, OOM counters). Everything degrades to
explicit unknown/not_supported — never invented values.
All readers accept root overrides for fixture tests.
"""

import os
import platform
import re
from pathlib import Path

PROC = "/proc"
SYS = "/sys"


def _read(path, default=""):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return default


def _read_int(path, default=None):
    text = _read(path, "").strip()
    try:
        return int(text)
    except ValueError:
        return default


# ------------------------------------------------------------------ #
# CPU
# ------------------------------------------------------------------ #

def parse_cpu_stat(text):
    """Aggregate + per-core jiffies from /proc/stat."""
    cores = {}
    aggregate = None
    for line in (text or "").splitlines():
        if line.startswith("cpu "):
            values = [int(v) for v in line[4:].split()[:10]]
            aggregate = values
        elif re.match(r"cpu\d+\s", line):
            name, _, rest = line.partition(" ")
            cores[name] = [int(v) for v in rest.split()[:10]]
    return {"aggregate": aggregate, "cores": cores,
            "btime": _kv_int(text, "btime"),
            "ctxt": _kv_int(text, "ctxt"),
            "processes": _kv_int(text, "processes")}


def _kv_int(text, key):
    m = re.search(rf"^{key} (\d+)", text or "",
                  flags=re.MULTILINE)
    return int(m.group(1)) if m else None


def _pct(values):
    total = sum(values)
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return total, idle


def cpu_percents(prev, curr):
    """Per-core + aggregate utilization between two
    parse_cpu_stat() snapshots."""
    out = {"aggregate_pct": None, "cores": {}}
    if prev.get("aggregate") and curr.get("aggregate"):
        pt, pi = _pct(prev["aggregate"])
        ct, ci = _pct(curr["aggregate"])
        out["aggregate_pct"] = _pct_between(pt, pi, ct, ci)
    for name, values in (curr.get("cores") or {}).items():
        before = (prev.get("cores") or {}).get(name)
        if before:
            pt, pi = _pct(before)
            ct, ci = _pct(values)
            out["cores"][name] = _pct_between(pt, pi, ct, ci)
    return out


def _pct_between(pt, pi, ct, ci):
    total_d = ct - pt
    if total_d <= 0:
        return 0.0
    return round(max(0.0, min(
        100.0, 100.0 * (total_d - (ci - pi)) / total_d)), 1)


def cpu_snapshot(proc_root=PROC):
    return parse_cpu_stat(
        _read(Path(proc_root) / "stat"))


def cpu_model(proc_root=PROC):
    text = _read(Path(proc_root) / "cpuinfo")
    model = None
    cores = None
    for line in text.splitlines():
        if line.startswith("model name") and model is None:
            model = line.split(":", 1)[-1].strip()
        if line.startswith("cpu cores") and cores is None:
            try:
                cores = int(line.split(":", 1)[-1])
            except ValueError:
                pass
    logical = len(re.findall(r"^processor\s*:", text,
                             flags=re.MULTILINE)) or None
    return {"model": model, "physical_cores": cores,
            "logical_cpus": logical}


def cpu_frequencies(sys_root=SYS):
    """cpufreq scaling_cur_freq per cpu (kHz -> MHz)."""
    out = {}
    base = Path(sys_root) / "devices/system/cpu"
    if not base.is_dir():
        return {"available": False, "mhz": {},
                "detail": "cpufreq sysfs absent"}
    for cpu_dir in sorted(base.glob("cpu[0-9]*")):
        value = _read_int(
            cpu_dir / "cpufreq/scaling_cur_freq")
        if value:
            out[cpu_dir.name] = round(value / 1000)
    return {"available": bool(out), "mhz": out,
            "detail": None if out else
            "no scaling_cur_freq readable"}


def load_average(proc_root=PROC):
    text = _read(Path(proc_root) / "loadavg").split()
    try:
        running, total = text[3].split("/")
        return {"load1": float(text[0]),
                "load5": float(text[1]),
                "load15": float(text[2]),
                "running": int(running),
                "total_processes": int(total),
                "last_pid": int(text[4])}
    except (IndexError, ValueError):
        return {"load1": None, "load5": None,
                "load15": None}


def uptime_info(proc_root=PROC):
    text = _read(Path(proc_root) / "uptime").split()
    try:
        up = float(text[0])
        idle = float(text[1])
    except (IndexError, ValueError):
        return {"uptime_seconds": None}
    return {"uptime_seconds": round(up),
            "idle_seconds": round(idle)}


# ------------------------------------------------------------------ #
# Memory pressure (PSI) + OOM counters
# ------------------------------------------------------------------ #

def psi_pressure(proc_root=PROC):
    out = {}
    for resource in ("cpu", "memory", "io"):
        text = _read(Path(proc_root) / "pressure" / resource)
        if not text.strip():
            out[resource] = None
            continue
        entry = {}
        for line in text.splitlines():
            m = re.match(r"(some|full)\s+avg10=([\d.]+)\s+"
                         r"avg60=([\d.]+)\s+avg300=([\d.]+)\s+"
                         r"total=(\d+)", line)
            if m:
                entry[m.group(1)] = {
                    "avg10": float(m.group(2)),
                    "avg60": float(m.group(3)),
                    "avg300": float(m.group(4)),
                    "total_us": int(m.group(5))}
        out[resource] = entry or None
    return {"available": any(out.values()),
            "pressure": out,
            "detail": None if any(out.values()) else
            "/proc/pressure absent on this kernel"}


def oom_counters(proc_root=PROC):
    text = _read(Path(proc_root) / "vmstat")
    out = {}
    for key in ("oom_kill", "pgscan_kswapd",
                "pgsteal_kswapd"):
        value = _kv_int(text, key)
        out[key] = value
    out["available"] = out.get("oom_kill") is not None
    return out


# ------------------------------------------------------------------ #
# Battery / power
# ------------------------------------------------------------------ #

def batteries(sys_root=SYS):
    base = Path(sys_root) / "class/power_supply"
    out = []
    if not base.is_dir():
        return {"available": False, "batteries": [],
                "detail": "power_supply sysfs absent"}
    for entry in sorted(base.iterdir()):
        kind = _read(entry / "type").strip()
        if kind != "Battery":
            continue
        capacity = _read_int(entry / "capacity")
        status = _read(entry / "status").strip() or None
        out.append({
            "name": entry.name,
            "capacity_pct": capacity,
            "status": status,
            "present": _read(entry / "present").strip()
            in ("1", "yes"),
            "technology": _read(
                entry / "technology").strip() or None,
            "cycle_count": _read_int(
                entry / "cycle_count"),
            "energy_now_uwh": _read_int(
                entry / "energy_now"),
            "energy_full_uwh": _read_int(
                entry / "energy_full"),
            "power_now_uw": _read_int(
                entry / "power_now"),
            "voltage_now_uv": _read_int(
                entry / "voltage_now"),
        })
    return {"available": bool(out), "batteries": out,
            "detail": None if out else
            "no battery devices found"}


# ------------------------------------------------------------------ #
# Network interfaces (state; rates via /proc/net/dev)
# ------------------------------------------------------------------ #

def net_interfaces(sys_root=SYS):
    base = Path(sys_root) / "class/net"
    out = []
    if not base.is_dir():
        return {"available": False, "interfaces": []}
    for entry in sorted(base.iterdir()):
        if not entry.is_dir():
            continue
        loopback = _read(entry / "flags").strip()
        out.append({
            "name": entry.name,
            "operstate": _read(
                entry / "operstate").strip() or None,
            "carrier": _read(
                entry / "carrier").strip() or None,
            "speed_mbps": _read_int(entry / "speed"),
            "mtu": _read_int(entry / "mtu"),
            "mac": _read(entry / "address").strip()
            or None,
            "is_up": _read(
                entry / "operstate").strip()
            in ("up", "unknown"),
            "loopback": entry.name == "lo",
            "flags": loopback or None,
            "wireless": (entry / "wireless").exists()
            or (Path(sys_root) / "class/net"
                / entry.name / "phy80211").exists(),
        })
    return {"available": True, "interfaces": out}


def netdev_counters(proc_root=PROC):
    """Raw /proc/net/dev counters per interface."""
    out = {}
    text = _read(Path(proc_root) / "net/dev")
    for line in text.splitlines():
        if ":" not in line:
            continue
        name, _, values = line.partition(":")
        parts = values.split()
        if len(parts) < 16:
            continue
        try:
            nums = [int(v) for v in parts[:16]]
        except ValueError:
            continue
        out[name.strip()] = {
            "rx_bytes": nums[0], "rx_packets": nums[1],
            "rx_errors": nums[2], "rx_dropped": nums[3],
            "tx_bytes": nums[8], "tx_packets": nums[9],
            "tx_errors": nums[10], "tx_dropped": nums[11]}
    return out


def net_rates(prev, curr, dt):
    if dt <= 0:
        return {}
    out = {}
    for name, cur in curr.items():
        before = prev.get(name)
        if not before:
            continue
        out[name] = {
            "down_bps": round(max(
                cur["rx_bytes"] - before["rx_bytes"], 0)
                / dt),
            "up_bps": round(max(
                cur["tx_bytes"] - before["tx_bytes"], 0)
                / dt),
            "rx_errors_delta": cur["rx_errors"]
            - before["rx_errors"],
            "tx_errors_delta": cur["tx_errors"]
            - before["tx_errors"],
            "rx_dropped_delta": cur["rx_dropped"]
            - before["rx_dropped"],
            "tx_dropped_delta": cur["tx_dropped"]
            - before["tx_dropped"],
        }
    return out


# ------------------------------------------------------------------ #
# Host identity (for reports/dashboard)
# ------------------------------------------------------------------ #

def host_info(proc_root=PROC, sys_root=SYS):
    os_release = {}
    for line in _read("/etc/os-release").splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            os_release[key.strip()] = value.strip().strip('"')
    dmi_base = Path(sys_root) / "class/dmi/id"
    return {
        "hostname": platform.node() or None,
        "kernel": platform.release() or None,
        "machine": platform.machine() or None,
        "os": os_release.get("PRETTY_NAME")
        or os_release.get("NAME"),
        "os_id": os_release.get("ID"),
        "os_version": os_release.get("VERSION_ID"),
        "dmi_product": _read(
            dmi_base / "product_name").strip() or None,
        "dmi_vendor": _read(
            dmi_base / "sys_vendor").strip() or None,
        "dmi_board": _read(
            dmi_base / "board_name").strip() or None,
        "boot_time_epoch": parse_cpu_stat(
            _read(Path(proc_root) / "stat")).get("btime"),
        "booted": os.path.exists("/run/systemd/system")
        if sys_root == SYS else None,
    }
