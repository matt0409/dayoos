"""Dayo Performance Center engine (Phase 13).

Live metrics come from /proc, /sys, systemd-analyze and
power-profiles-daemon — never invented numbers. Static hardware info
(GPU vendor/driver/renderer, CPU model) is delegated to the Phase 9
Device Manager engine (``dayo_devices``) when available.

Safeguards:
  * every mutation requires confirm=True at the engine layer;
  * essential services are protected (see PROTECTED_*);
  * privileged operations go through pkexec and record a reversible
    state entry (previous value) in the per-user state file;
  * system-scope changes attempt a Phase 6 /etc config backup first
    (best-effort, noted honestly when unavailable);
  * diagnostics never kill processes or change settings by themselves.

No kernel memory settings are changed anywhere (see the
``swappiness-review`` catalog entry — recommendation only).
"""

from __future__ import annotations

import configparser
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

APP_NAME = "dayo-performance"
STATE_SUBDIR = Path("dayoos") / "performance.json"


class PerfError(Exception):
    pass


class ConfirmationRequired(PerfError):
    pass


class ProtectedError(PerfError):
    pass


# --------------------------------------------------------------------------- #
# Small helpers (mirrors the established Dayo engine patterns)
# --------------------------------------------------------------------------- #
def _read(path, default=None):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return default


def _run(args, timeout=25):
    try:
        proc = subprocess.run(args, capture_output=True, text=True,
                              timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _which(tool):
    return shutil.which(tool)


def _is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def _admin_argv(args):
    return list(args) if _is_root() else ["pkexec", *args]


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"Confirmation required for: {what}. Nothing was changed.")


def proc_root():
    return Path(os.environ.get("DAYO_PERF_PROC_ROOT", "/proc"))


def sys_root():
    return Path(os.environ.get("DAYO_PERF_SYS_ROOT", "/sys"))


def _devices():
    try:
        from dayo_devices import engine as dev
        return dev
    except ImportError:
        return None


def _backup():
    try:
        from dayo_backup import engine as backup
        return backup
    except ImportError:
        return None


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def config_home():
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return Path(xdg) if xdg else Path.home() / ".config"


def cache_home():
    xdg = os.environ.get("XDG_CACHE_HOME")
    return Path(xdg) if xdg else Path.home() / ".cache"


# --------------------------------------------------------------------------- #
# State file: applied optimizations with reversal data
# --------------------------------------------------------------------------- #
def state_path():
    return config_home() / STATE_SUBDIR


def load_state():
    raw = _read(state_path(), "")
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                data.setdefault("applied", {})
                data.setdefault("history", [])
                return data
        except ValueError:
            pass
    return {"applied": {}, "history": []}


def save_state(state):
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n")


def _record(action_id, params, previous, note=""):
    state = load_state()
    entry = {"params": params, "previous": previous, "note": note,
             "at": _now_iso()}
    state["applied"][action_id] = entry
    state["history"].append({"action": action_id, **entry})
    save_state(state)
    return entry


def _pop_record(action_id):
    state = load_state()
    entry = state["applied"].pop(action_id, None)
    if entry is not None:
        state["history"].append({"action": action_id, "reverted_at":
                                 _now_iso(), **entry})
        save_state(state)
    return entry


def applied_optimizations():
    return load_state()["applied"]


# --------------------------------------------------------------------------- #
# /proc parsers (pure functions over text — unit-tested with fixtures)
# --------------------------------------------------------------------------- #
def parse_meminfo(text):
    """Return byte counts from /proc/meminfo content."""
    keys = {
        "MemTotal": "total_bytes", "MemAvailable": "available_bytes",
        "MemFree": "free_bytes", "Buffers": "buffers_bytes",
        "Cached": "cached_bytes", "Shmem": "shmem_bytes",
        "SReclaimable": "sreclaimable_bytes",
        "SwapTotal": "swap_total_bytes", "SwapFree": "swap_free_bytes",
    }
    out = {}
    for line in text.splitlines():
        m = re.match(r"(\w+):\s+(\d+)\s*kB", line)
        if m and m.group(1) in keys:
            out[keys[m.group(1)]] = int(m.group(2)) * 1024
    total = out.get("total_bytes") or 0
    avail = out.get("available_bytes", out.get("free_bytes", 0))
    swap_total = out.get("swap_total_bytes", 0)
    swap_free = out.get("swap_free_bytes", 0)
    out["used_bytes"] = max(total - avail, 0) if total else 0
    out["swap_used_bytes"] = max(swap_total - swap_free, 0)
    out["used_pct"] = (100.0 * out["used_bytes"] / total) if total else 0.0
    out["swap_used_pct"] = (100.0 * out["swap_used_bytes"] / swap_total
                            if swap_total else 0.0)
    return out


def parse_cpu_stat(text):
    """Aggregate user..guest_nice from the "cpu " line of /proc/stat."""
    for line in text.splitlines():
        if line.startswith("cpu "):
            values = [int(v) for v in line[4:].split()[:10]]
            break
    else:
        raise PerfError("/proc/stat has no aggregate cpu line")
    idle = values[3] + (values[4] if len(values) > 4 else 0)  # idle+iowait
    return {"total": sum(values), "idle": idle}


def cpu_percent(prev, curr):
    total_d = curr["total"] - prev["total"]
    idle_d = curr["idle"] - prev["idle"]
    if total_d <= 0:
        return 0.0
    return max(0.0, min(100.0, 100.0 * (total_d - idle_d) / total_d))


def meminfo(root=None):
    """Parsed /proc/meminfo for the given proc root (default: live)."""
    root = Path(root) if root else proc_root()
    return parse_meminfo(_read(root / "meminfo", "") or "")


def parse_loadavg(text):
    parts = text.split()
    try:
        return {"load1": float(parts[0]), "load5": float(parts[1]),
                "load15": float(parts[2])}
    except (IndexError, ValueError):
        return {"load1": 0.0, "load5": 0.0, "load15": 0.0}


def parse_pressure(text):
    """Parse one /proc/pressure file ('some avg10=..' lines)."""
    out = {}
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        kind = parts[0]
        vals = {}
        for token in parts[1:]:
            if "=" in token:
                k, v = token.split("=", 1)
                try:
                    vals[k] = float(v)
                except ValueError:
                    pass
        out[kind] = vals
    return out


def pressure_info(root=None):
    root = Path(root) if root else proc_root()
    out = {}
    for name in ("memory", "cpu", "io"):
        text = _read(root / "pressure" / name)
        out[name] = parse_pressure(text) if text else None
    return out


def parse_diskstats(text):
    out = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 14:
            continue
        name = fields[2]
        try:
            out[name] = {
                "reads_sectors": int(fields[5]),
                "writes_sectors": int(fields[9]),
                "io_ticks_ms": int(fields[12]),
            }
        except ValueError:
            continue
    return out


_SKIP_DISKS = ("loop", "ram")


def disk_rates(prev, curr, dt):
    if dt <= 0:
        return {}
    out = {}
    for name, cur in curr.items():
        if any(name.startswith(p) for p in _SKIP_DISKS):
            continue
        old = prev.get(name)
        if not old:
            continue
        read_bps = max(cur["reads_sectors"] - old["reads_sectors"], 0) \
            * 512 / dt
        write_bps = max(cur["writes_sectors"] - old["writes_sectors"], 0) \
            * 512 / dt
        busy = (cur["io_ticks_ms"] - old["io_ticks_ms"]) / (dt * 1000.0) \
            * 100.0
        out[name] = {"read_bps": read_bps, "write_bps": write_bps,
                     "busy_pct": max(0.0, min(100.0, busy))}
    return out


def parse_netdev(text):
    out = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        name, rest = line.split(":", 1)
        name = name.strip()
        fields = rest.split()
        if len(fields) < 9:
            continue
        try:
            out[name] = {"rx_bytes": int(fields[0]),
                         "tx_bytes": int(fields[8])}
        except ValueError:
            continue
    return out


def net_rates(prev, curr, dt):
    if dt <= 0:
        return {}
    out = {}
    for name, cur in curr.items():
        old = prev.get(name)
        if not old:
            continue
        out[name] = {
            "rx_bps": max(cur["rx_bytes"] - old["rx_bytes"], 0) / dt,
            "tx_bps": max(cur["tx_bytes"] - old["tx_bytes"], 0) / dt,
            "rx_bytes": cur["rx_bytes"], "tx_bytes": cur["tx_bytes"],
        }
    return out


def parse_process_stat(text):
    left = text.index("(")
    right = text.rindex(")")
    pid = int(text[:left])
    comm = text[left + 1:right]
    rest = text[right + 2:].split()
    return {
        "pid": pid, "name": comm, "state": rest[0],
        "cpu_ticks": int(rest[11]) + int(rest[12]),  # utime+stime
        "rss_pages": int(rest[21]) if len(rest) > 21 else 0,
    }


_PAGE_SIZE = 4096


def processes_snapshot(root=None):
    root = Path(root) if root else proc_root()
    out = {}
    try:
        entries = list(root.iterdir())
    except OSError:
        return out
    for entry in entries:
        if not entry.name.isdigit():
            continue
        stat = _read(entry / "stat")
        if not stat:
            continue
        try:
            proc = parse_process_stat(stat)
        except (ValueError, IndexError):
            continue
        rss_kb = None
        status = _read(entry / "status", "") or ""
        m = re.search(r"^VmRSS:\s+(\d+)\s*kB", status, re.M)
        if m:
            rss_kb = int(m.group(1))
        proc["rss_bytes"] = (rss_kb * 1024 if rss_kb is not None
                             else proc["rss_pages"] * _PAGE_SIZE)
        cmdline = _read(entry / "cmdline", "") or ""
        first = cmdline.split("\x00")[0].strip()
        if first:
            proc["command"] = first
        else:
            proc["command"] = proc["name"]
        out[proc["pid"]] = proc
    return out


def process_rates(prev, curr, dt, top=25, clk_tck=None):
    if dt <= 0:
        return []
    if clk_tck is None:
        clk_tck = os.sysconf("SC_CLK_TCK")
    rows = []
    for pid, proc in curr.items():
        old = prev.get(pid)
        cpu_pct = 0.0
        if old:
            cpu_pct = ((proc["cpu_ticks"] - old["cpu_ticks"]) / clk_tck
                       / dt * 100.0)
        rows.append({**proc, "cpu_pct": max(cpu_pct, 0.0)})
    rows.sort(key=lambda r: (r["cpu_pct"], r["rss_bytes"]), reverse=True)
    return rows[:top]


def snapshot(root=None):
    root = Path(root) if root else proc_root()
    procs = processes_snapshot(root)
    return {
        "at": time.time(),
        "cpu": parse_cpu_stat(_read(root / "stat", "") or ""),
        "disk": parse_diskstats(_read(root / "diskstats", "") or ""),
        "net": parse_netdev(_read(root / "net" / "dev", "") or ""),
        "processes": procs,
        "process_count": len(procs),
    }


def rates_between(prev, curr, top=25):
    dt = curr["at"] - prev["at"]
    return {
        "interval_seconds": dt,
        "cpu_pct": cpu_percent(prev["cpu"], curr["cpu"]),
        "disks": disk_rates(prev["disk"], curr["disk"], dt),
        "network": net_rates(prev["net"], curr["net"], dt),
        "processes": process_rates(prev["processes"], curr["processes"],
                                   dt, top=top),
    }


def measure(seconds=1.0, root=None, top=25):
    """Two-sample measurement over *seconds* (default 1 s)."""
    first = snapshot(root)
    time.sleep(max(seconds, 0.05))
    second = snapshot(root)
    return {"rates": rates_between(first, second, top=top),
            "second": second}


# --------------------------------------------------------------------------- #
# /sys readers: frequency, temperatures, battery, GPU live numbers
# --------------------------------------------------------------------------- #
def _read_int(path, default=None):
    text = _read(path)
    if text is None:
        return default
    try:
        return int(text.strip())
    except ValueError:
        return default


def cpu_freq_info(root=None):
    root = Path(root) if root else sys_root()
    base = root / "devices" / "system" / "cpu" / "cpufreq"
    policies = []
    try:
        entries = sorted(base.glob("policy*"))
    except OSError:
        entries = []
    for pol in entries:
        cur = _read_int(pol / "scaling_cur_freq")
        mx = _read_int(pol / "cpuinfo_max_freq")
        policies.append({
            "policy": pol.name,
            "current_mhz": (cur / 1000.0) if cur else None,
            "max_mhz": (mx / 1000.0) if mx else None,
            "governor": (_read(pol / "scaling_governor", "") or "").strip()
            or None,
            "driver": (_read(pol / "scaling_driver", "") or "").strip()
            or None,
        })
    currents = [p["current_mhz"] for p in policies if p["current_mhz"]]
    maxes = [p["max_mhz"] for p in policies if p["max_mhz"]]
    return {
        "policies": policies,
        "governors": sorted({p["governor"] for p in policies if p["governor"]}),
        "current_mhz_avg": (statistics.fmean(currents) if currents else None),
        "max_mhz": (max(maxes) if maxes else None),
    }


def temps_info(root=None):
    root = Path(root) if root else sys_root()
    out = []
    hwmon_base = root / "class" / "hwmon"
    try:
        hwmons = sorted(hwmon_base.glob("hwmon*"))
    except OSError:
        hwmons = []
    for hw in hwmons:
        chip = (_read(hw / "name", "") or "").strip() or hw.name
        for inp in sorted(hw.glob("temp*_input")):
            milli = _read_int(inp)
            if milli is None:
                continue
            label_path = inp.with_name(inp.name.replace("_input", "_label"))
            label = (_read(label_path, "") or "").strip()
            out.append({"source": chip, "label": label or inp.stem,
                        "celsius": milli / 1000.0})
    tz_base = root / "class" / "thermal"
    try:
        zones = sorted(tz_base.glob("thermal_zone*"))
    except OSError:
        zones = []
    for zone in zones:
        milli = _read_int(zone / "temp")
        if milli is None:
            continue
        ztype = (_read(zone / "type", "") or "").strip() or zone.name
        out.append({"source": ztype, "label": zone.name,
                    "celsius": milli / 1000.0})
    return out


def battery_info(root=None):
    root = Path(root) if root else sys_root()
    base = root / "class" / "power_supply"
    batteries = []
    on_ac = None
    try:
        entries = sorted(base.iterdir())
    except OSError:
        entries = []
    for entry in entries:
        etype = (_read(entry / "type", "") or "").strip()
        if etype == "Mains" or entry.name.startswith(("AC", "ADP")):
            online = _read_int(entry / "online")
            if online is not None:
                on_ac = (online == 1) if on_ac is None else on_ac or online == 1
            continue
        if etype != "Battery" and not entry.name.startswith("BAT"):
            continue
        cap = _read_int(entry / "capacity")
        status = (_read(entry / "status", "") or "").strip() or None
        energy_now = _read_int(entry / "energy_now")
        energy_full = _read_int(entry / "energy_full")
        charge_now = _read_int(entry / "charge_now")
        charge_full = _read_int(entry / "charge_full")
        now = energy_now if energy_now is not None else charge_now
        full = energy_full if energy_full is not None else charge_full
        health = None
        if now is not None and full:
            health = 100.0 * now / full
        minutes = _read_int(entry / "time_to_empty_now")
        if minutes is None and now is not None:
            power = _read_int(entry / "power_now")
            if power:
                minutes = int(now / power * 60)
        batteries.append({
            "name": entry.name, "capacity_pct": cap, "status": status,
            "health_pct": health,
            "minutes_to_empty": minutes,
            "cycle_count": _read_int(entry / "cycle_count"),
            "present": (_read_int(entry / "present") or 1) == 1,
        })
    return {"batteries": batteries, "on_ac": on_ac}


_GPU_VENDOR = {0x8086: "intel", 0x1002: "amd", 0x1022: "amd",
               0x10de: "nvidia"}
_GPU_BUSY_FILES = ("gpu_busy_percent", "gt_busy_percent")


def _glxinfo_renderer(runner=_run):
    if not _which("glxinfo"):
        return None
    rc, out, _err = runner(["glxinfo", "-B"])
    if rc != 0:
        return None
    info = {}
    for line in out.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            info[key.strip()] = value.strip()
    renderer = info.get("OpenGL renderer string")
    if not renderer:
        return None
    return {"renderer": renderer,
            "vendor": info.get("OpenGL vendor string"),
            "version": info.get("OpenGL version")}


def gpu_info(root=None, runner=_run):
    """Live GPU numbers from sysfs + static detail from Device Manager."""
    root = Path(root) if root else sys_root()
    gpus = []
    drm_base = root / "class" / "drm"
    try:
        cards = sorted(p for p in drm_base.glob("card[0-9]*")
                       if p.is_dir())
    except OSError:
        cards = []
    for card in cards:
        device = card / "device"
        vendor_hex = (_read(device / "vendor", "") or "").strip()
        try:
            vendor_id = int(vendor_hex, 16)
        except ValueError:
            vendor_id = None
        driver = None
        uevent = _read(device / "uevent", "") or ""
        for line in uevent.splitlines():
            if line.startswith("DRIVER="):
                driver = line.split("=", 1)[1].strip()
        if driver is None:
            try:
                driver = device.joinpath("driver").resolve().name
            except OSError:
                driver = None
        busy = None
        for rel in _GPU_BUSY_FILES:
            busy = _read_int(device / rel)
            if busy is not None:
                break
        gpus.append({
            "card": card.name,
            "vendor": _GPU_VENDOR.get(vendor_id, "other"),
            "vendor_id": vendor_hex or None,
            "device_id": (_read(device / "device", "") or "").strip() or None,
            "driver": driver,
            "busy_pct": busy,
            "vram_total_bytes": _read_int(device / "mem_info_vram_total"),
            "vram_used_bytes": _read_int(device / "mem_info_vram_used"),
        })
    # Static enrichment (renderer etc.) from Device Manager when present.
    dev = _devices()
    static = []
    if dev is not None:
        try:
            static = dev.gpus() or []
        except Exception:
            static = []
    for idx, gpu in enumerate(gpus):
        match = static[idx] if idx < len(static) else None
        if match:
            gpu["name"] = match.get("model") or match.get("name")
            gpu["compatibility"] = match.get("compatibility")
            gpu["renderers"] = match.get("renderers")
            gpu["outputs"] = match.get("outputs")
        else:
            gpu.setdefault("renderers", None)
    if gpus and all(g.get("renderers") is None for g in gpus):
        renderer = _glxinfo_renderer(runner)
        if renderer:
            gpus[0]["renderers"] = renderer
    return gpus


# --------------------------------------------------------------------------- #
# Boot analysis (systemd-analyze; honest "unavailable" without a boot)
# --------------------------------------------------------------------------- #
def boot_analysis(runner=_run):
    if not _which("systemd-analyze"):
        return {"available": False,
                "reason": "systemd-analyze is not installed."}
    rc, out, err = runner(["systemd-analyze", "time"])
    if rc != 0:
        return {"available": False,
                "reason": f"systemd-analyze failed: {(err or out).strip()[:200]}"}
    times = {}
    for line in out.splitlines():
        m = re.match(r"(.+?)\s*=\s*([\d.]+)s\s*$", line.strip())
        if m:
            times[m.group(1).strip()] = float(m.group(2))
            continue
        m = re.match(r"(.+?) reached after ([\d.]+)s", line.strip())
        if m:
            times[f"{m.group(1).strip()} reached"] = float(m.group(2))
    blame = []
    rc2, out2, _err2 = runner(
        ["systemd-analyze", "blame", "--no-pager"])
    if rc2 == 0:
        for line in out2.splitlines():
            m = re.match(r"([\d.]+)s\s+(\S+)", line.strip())
            if m:
                blame.append({"service": m.group(2),
                              "seconds": float(m.group(1))})
        blame.sort(key=lambda b: b["seconds"], reverse=True)
    return {"available": True, "times_seconds": times,
            "slowest_services": blame[:10]}


# --------------------------------------------------------------------------- #
# Overview assembly
# --------------------------------------------------------------------------- #
def _cpu_model(dev):
    if dev is not None:
        try:
            info = dev.cpu_info() or {}
            if info.get("model"):
                return info
        except Exception:
            pass
    text = _read(proc_root() / "cpuinfo", "") or ""
    model = None
    processors = 0
    for line in text.splitlines():
        if line.startswith("processor"):
            processors += 1
        elif line.startswith("model name") and model is None:
            model = line.split(":", 1)[1].strip()
    return {"model": model, "logical_cpus": processors, "kernel": None}


def overview(include_boot=False, runner=_run):
    root = proc_root()
    dev = _devices()
    mem = parse_meminfo(_read(root / "meminfo", "") or "")
    load = parse_loadavg(_read(root / "loadavg", "") or "")
    uptime_s = None
    up_text = (_read(root / "uptime", "") or "").split()
    if up_text:
        try:
            uptime_s = float(up_text[0])
        except ValueError:
            uptime_s = None
    result = {
        "cpu_info": _cpu_model(dev),
        "memory": mem,
        "load": load,
        "uptime_seconds": uptime_s,
        "pressure": pressure_info(root),
        "cpu_freq": cpu_freq_info(),
        "temperatures": temps_info(),
        "battery": battery_info(),
        "gpus": gpu_info(runner=runner),
        "profile": profile_current(runner),
    }
    if include_boot:
        result["boot"] = boot_analysis(runner)
    return result


# --------------------------------------------------------------------------- #
# Startup applications (XDG autostart; per-user overrides only)
# --------------------------------------------------------------------------- #
def _autostart_dirs():
    return [config_home() / "autostart", Path("/etc/xdg/autostart")]


def _parse_desktop(text):
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    try:
        parser.read_string(text)
    except configparser.Error:
        return None
    if not parser.has_section("Desktop Entry"):
        return None
    return dict(parser["Desktop Entry"])


def _desktop_enabled(entry):
    if (entry.get("Hidden") or "").strip().lower() == "true":
        return False
    if (entry.get("X-GNOME-Autostart-enabled") or "").strip().lower() \
            == "false":
        return False
    return True


def list_startup_apps(config_home_path=None):
    user_dir = (Path(config_home_path) / "autostart"
                if config_home_path else _autostart_dirs()[0])
    dirs = [Path("/etc/xdg/autostart"), user_dir]  # user overrides system
    apps = {}
    for directory in dirs:
        try:
            files = sorted(directory.glob("*.desktop"))
        except OSError:
            continue
        for path in files:
            entry = _parse_desktop(_read(path, "") or "")
            if entry is None:
                continue
            apps[path.name] = {
                "id": path.name,
                "name": entry.get("Name") or path.stem,
                "exec": entry.get("Exec") or "",
                "enabled": _desktop_enabled(entry),
                "path": str(path),
                "user_override": path.parent == user_dir,
                "comment": entry.get("Comment") or "",
            }
    return sorted(apps.values(), key=lambda a: a["name"].lower())


def _with_hidden(text, enabled):
    """Return desktop-file text with Hidden set (line-preserving)."""
    lines = text.splitlines()
    out = []
    in_entry = False
    done = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_entry and not done:
                out.append(f"Hidden={'false' if enabled else 'true'}")
                done = True
            in_entry = stripped == "[Desktop Entry]"
            out.append(line)
            continue
        if in_entry and stripped.startswith("Hidden=") and not done:
            out.append(f"Hidden={'false' if enabled else 'true'}")
            done = True
            continue
        out.append(line)
    if in_entry and not done:
        out.append(f"Hidden={'false' if enabled else 'true'}")
    if not done and "[Desktop Entry]" not in lines:
        out.insert(0, "[Desktop Entry]")
        out.insert(1, f"Hidden={'false' if enabled else 'true'}")
    return "\n".join(out) + "\n"


def set_startup_enabled(app_id, enabled, confirm=False):
    """Enable/disable an autostart app via a per-user override file.

    System files are never edited; disabling writes Hidden=true into
    ~/.config/autostart/<app>; enabling writes Hidden=false there
    (or removes an override that only hid a system entry).
    """
    _require_confirm(confirm, f"{'enabling' if enabled else 'disabling'} "
                              f"startup application {app_id}")
    apps = {a["id"]: a for a in list_startup_apps()}
    if app_id not in apps:
        raise PerfError(f"Unknown startup application: {app_id}")
    source_text = _read(apps[app_id]["path"], "") or ""
    user_file = config_home() / "autostart" / app_id
    user_file.parent.mkdir(parents=True, exist_ok=True)
    user_file.write_text(_with_hidden(source_text, enabled))
    return {"app_id": app_id, "enabled": enabled,
            "override": str(user_file)}


# --------------------------------------------------------------------------- #
# Services (systemd) with protection of essential units
# --------------------------------------------------------------------------- #
PROTECTED_PREFIXES = ("systemd-", "dbus", "polkit", "NetworkManager",
                      "sddm", "getty@", "dayoos-")
PROTECTED_EXACT = {
    "accounts-daemon.service", "udisks2.service", "upower.service",
    "cron.service", "rsyslog.service", "ssh.service", "sshd.service",
}


def is_protected(unit):
    name = unit[:-8] if unit.endswith(".service") else unit
    if f"{name}.service" in PROTECTED_EXACT:
        return True
    return any(name.startswith(p) for p in PROTECTED_PREFIXES)


def list_services(scope="system", runner=_run):
    args = ["systemctl", "list-unit-files", "--type=service",
            "--no-legend", "--no-pager"]
    if scope == "user":
        args.append("--user")
    rc, out, err = runner(args)
    if rc != 0:
        raise PerfError(f"systemctl failed: {(err or out).strip()[:200]}")
    services = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 2 or not parts[0].endswith(".service"):
            continue
        services.append({
            "unit": parts[0], "state": parts[1],
            "protected": is_protected(parts[0]),
        })
    return services


def set_service_enabled(unit, enabled, scope="system", confirm=False,
                        runner=_run):
    if not re.match(r"^[\w@.\-]+$", unit):
        raise PerfError(f"Invalid unit name: {unit!r}")
    _require_confirm(confirm, f"{'enabling' if enabled else 'disabling'} "
                              f"service {unit}")
    if is_protected(unit):
        raise ProtectedError(
            f"{unit} is an essential Dayo OS service and cannot be "
            "disabled from the Performance Center.")
    verb = "enable" if enabled else "disable"
    args = ["systemctl", verb, unit]
    if scope == "user":
        args.append("--user")
        rc, _out, err = runner(args)
    else:
        rc, _out, err = runner(_admin_argv(args))
    if rc != 0:
        raise PerfError(f"systemctl {verb} {unit} failed: "
                        f"{(err or '').strip()[:200]}")
    return {"unit": unit, "enabled": enabled, "scope": scope}


# --------------------------------------------------------------------------- #
# Power profiles (power-profiles-daemon via powerprofilesctl)
# --------------------------------------------------------------------------- #
PROFILES = {
    "power-saver": {
        "label": "Power Saver",
        "what": "power-profiles-daemon power-saver profile.",
        "why": "Lowers CPU/platform power ceilings for longer battery "
               "life; background work stays functional.",
        "risk": "Heavy workloads (compiles, games) run slower.",
    },
    "balanced": {
        "label": "Balanced",
        "what": "power-profiles-daemon balanced profile (Dayo default).",
        "why": "Sane default: full responsiveness without always-on "
               "maximum platform power.",
        "risk": "None beyond stock behavior.",
    },
    "performance": {
        "label": "Performance",
        "what": "power-profiles-daemon performance profile.",
        "why": "Highest sustained CPU/platform limits for plugged-in "
               "workloads.",
        "risk": "More heat, fan noise and battery drain; thermal "
               "limits still apply (no overclocking is involved).",
    },
}


def profile_current(runner=_run):
    if not _which("powerprofilesctl"):
        return None
    rc, out, _err = runner(["powerprofilesctl", "get"])
    if rc != 0:
        return None
    name = out.strip()
    return name or None


def profile_set(name, confirm=False, runner=_run):
    if name not in PROFILES:
        raise PerfError(f"Unknown profile {name!r}; choices: "
                        f"{', '.join(sorted(PROFILES))}")
    _require_confirm(confirm, f"setting power profile to {name}")
    if not _which("powerprofilesctl"):
        raise PerfError("powerprofilesctl is not installed "
                        "(power-profiles-daemon missing).")
    previous = profile_current(runner)
    rc, _out, err = runner(["powerprofilesctl", "set", name])
    if rc != 0:
        raise PerfError(f"powerprofilesctl set {name} failed: "
                        f"{(err or '').strip()[:200]}")
    _record("power-profile", {"profile": name}, previous,
            note="Revert restores the previous profile.")
    return {"profile": name, "previous": previous}


def recommended_profile(battery=None):
    """Hardware-aware safe default (never auto-selects performance)."""
    battery = battery if battery is not None else battery_info()
    on_ac = battery.get("on_ac")
    healths = [b["health_pct"] for b in battery["batteries"]
               if b.get("health_pct") is not None]
    if on_ac is False and healths and min(healths) < 70:
        return "power-saver"
    return "balanced"


# --------------------------------------------------------------------------- #
# Safe cleanup previews (regenerable caches only)
# --------------------------------------------------------------------------- #
def _dir_size(path):
    total = 0
    path = Path(path)
    if not path.exists():
        return 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                continue
    return total


def cache_inventory():
    journal_dir = Path("/var/log/journal")
    return {
        "apt_archives_bytes": _dir_size("/var/cache/apt/archives"),
        "journal_bytes": _dir_size(journal_dir),
        "thumbnails_bytes": _dir_size(cache_home() / "thumbnails"),
    }


def _pre_change_backup(label):
    """Best-effort Phase 6 /etc config backup before privileged changes."""
    backup = _backup()
    if backup is None or not _is_root():
        return {"backup": None,
                "note": "Phase 6 system backup not taken (engine "
                        "unavailable or not running as root); the "
                        "change itself is recorded for reversal."}
    try:
        dest = str(Path.home() / "DayoBackups")
        manifest = backup.create_backup(
            ["/etc"], dest, backup_type="config", scope="system",
            label=label)
        mid = manifest.get("id") if isinstance(manifest, dict) else None
        return {"backup": dest, "manifest_id": mid,
                "note": "Pre-change /etc backup taken with Dayo Backup."}
    except Exception as exc:  # best-effort by design; confirm still gates
        return {"backup": None, "note": f"Pre-change backup failed: {exc}"}


# --------------------------------------------------------------------------- #
# Optimization catalog (§14: what/why/risk/impact/reverse for every action)
# --------------------------------------------------------------------------- #
OPTIMIZATIONS = [
    {
        "id": "power-profile", "title": "Set power profile",
        "category": "Power",
        "what": "Sets the power-profiles-daemon profile "
                "(power-saver / balanced / performance).",
        "why": "Matches CPU and platform power policy to AC/battery "
               "state and workload.",
        "risk": "Performance raises heat and battery drain; "
                "power-saver slows heavy workloads. No overclocking "
                "or voltage changes are involved.",
        "impact": "Immediate; affects CPU frequency ceilings where "
                  "the daemon is supported.",
        "reversible": True, "needs_admin": False, "applyable": True,
    },
    {
        "id": "disable-autostart", "title": "Disable a startup application",
        "category": "Startup",
        "what": "Writes Hidden=true into your per-user autostart "
                "override for one application.",
        "why": "Removes login-time work for optional apps without "
               "touching system files.",
        "risk": "The app will not start automatically (it still "
                "launches manually); tray-integrated apps lose "
                "their background presence.",
        "impact": "Faster, lighter login for that app's share.",
        "reversible": True, "needs_admin": False, "applyable": True,
    },
    {
        "id": "disable-user-service", "title": "Disable a user service",
        "category": "Startup",
        "what": "Runs `systemctl --user disable <unit>` for an "
                "optional, non-essential user service.",
        "why": "Stops a background service from starting at login.",
        "risk": "Features depending on that service stop working "
                "until re-enabled. Essential/Dayo core services "
                "are refused.",
        "impact": "One fewer background process at login.",
        "reversible": True, "needs_admin": False, "applyable": True,
    },
    {
        "id": "disable-system-service", "title": "Disable a system service",
        "category": "Startup",
        "what": "Runs `systemctl disable` (administrator) for an "
                "optional system service, after a best-effort "
                "/etc config backup.",
        "why": "Removes a non-essential system service from boot.",
        "risk": "Dependent features break until re-enabled. "
                "Boot, network, security and desktop essentials "
                "are refused by the engine.",
        "impact": "Saves that service's boot time and idle resources.",
        "reversible": True, "needs_admin": True, "applyable": True,
    },
    {
        "id": "apt-cache-clean", "title": "Clean apt package cache",
        "category": "Storage",
        "what": "Runs `apt-get clean` (administrator), deleting "
                "downloaded .deb files in /var/cache/apt/archives.",
        "why": "The cache is regenerable; freeing it reclaims disk "
                "without touching installed packages or data.",
        "risk": "Offline reinstalls of the same versions need a "
                "re-download. Installed software is unaffected.",
        "impact": "Frees exactly the previewed cache size.",
        "reversible": False, "needs_admin": True, "applyable": True,
    },
    {
        "id": "journal-vacuum", "title": "Trim system journal",
        "category": "Storage",
        "what": "Runs `journalctl --vacuum-time=<days>d` "
                "(administrator) to age out old log entries.",
        "why": "Bounds log growth on small disks while keeping "
                "recent diagnostics.",
        "risk": "Old log entries beyond the window are deleted "
                "permanently; recent logs are kept.",
        "impact": "Frees journal space older than the window.",
        "reversible": False, "needs_admin": True, "applyable": True,
    },
    {
        "id": "thumbnail-clean", "title": "Clear thumbnail cache",
        "category": "Storage",
        "what": "Deletes ~/.cache/thumbnails (regenerated on "
                "demand by the file manager).",
        "why": "Thumbnail caches grow unbounded on media folders.",
        "risk": "File manager re-creates thumbnails lazily; no "
                "originals are touched.",
        "impact": "Frees exactly the previewed thumbnail size.",
        "reversible": False, "needs_admin": False, "applyable": True,
    },
    {
        "id": "kwin-reduce-effects", "title": "Reduce desktop effects (session)",
        "category": "Desktop",
        "what": "Unloads cosmetic KWin effects (blur, sliding "
                "popups) for the current session via D-Bus.",
        "why": "Lowers GPU compositing load on integrated graphics "
                "without changing any persistent configuration.",
        "risk": "Visual polish only; windows remain fully "
                "functional. Takes effect until KWin restarts.",
        "impact": "Less GPU work per frame; smoother rendering "
                  "on weak iGPUs.",
        "reversible": True, "needs_admin": False, "applyable": True,
    },
    {
        "id": "swappiness-review", "title": "Review vm.swappiness (recommendation only)",
        "category": "Memory",
        "what": "Shows the current swappiness value and explains "
                "the trade-off. Dayo Performance Center never "
                "changes kernel memory settings.",
        "why": "Swappiness tuning is workload-specific and cannot "
                "be validated without testing on your hardware.",
        "risk": "Lowering swappiness can exhaust RAM earlier on "
                "small-memory systems; raising it increases disk "
                "swap activity.",
        "impact": "None — informational by design (§4 policy).",
        "reversible": True, "needs_admin": False, "applyable": False,
    },
]

_KWIN_EFFECTS = ("blur", "slidingpopups")


def optimization_by_id(action_id):
    for opt in OPTIMIZATIONS:
        if opt["id"] == action_id:
            return opt
    raise PerfError(f"Unknown optimization: {action_id}")


def swappiness_value(proc=None):
    root = Path(proc) if proc else proc_root()
    text = (_read(root / "sys" / "vm" / "swappiness", "") or "").strip()
    try:
        return int(text)
    except ValueError:
        return None


def _gdbus_effect(verb, effect, runner=_run):
    args = ["gdbus", "call", "--session", "--dest", "org.kde.KWin",
            "--object-path", "/Effects", "--method",
            f"org.kde.kwin.Effects.{verb}", effect]
    rc, _out, err = runner(args)
    return rc == 0, (err or "").strip()


def apply_optimization(action_id, params=None, confirm=False, runner=_run):
    params = params or {}
    opt = optimization_by_id(action_id)
    if not opt["applyable"]:
        raise PerfError(
            f"{action_id} is recommendation-only: {opt['what']}")
    _require_confirm(confirm, f"applying optimization '{opt['title']}'")
    result = {"action": action_id, "title": opt["title"]}

    if action_id == "power-profile":
        result.update(profile_set(params.get("profile", "balanced"),
                                  confirm=True, runner=runner))
    elif action_id == "disable-autostart":
        app_id = params.get("app_id", "")
        if not app_id:
            raise PerfError("disable-autostart needs params: app_id.")
        result.update(set_startup_enabled(app_id, False, confirm=True))
        _record(action_id, {"app_id": app_id}, {"enabled": True})
    elif action_id == "disable-user-service":
        unit = params.get("unit", "")
        result.update(set_service_enabled(unit, False, scope="user",
                                          confirm=True, runner=runner))
        _record(action_id, {"unit": unit}, {"enabled": True})
    elif action_id == "disable-system-service":
        unit = params.get("unit", "")
        if is_protected(unit):
            raise ProtectedError(
                f"{unit} is essential and cannot be disabled.")
        backup_info = _pre_change_backup("pre-performance-change")
        result.update(backup_info)
        result.update(set_service_enabled(unit, False, scope="system",
                                          confirm=True, runner=runner))
        _record(action_id, {"unit": unit}, {"enabled": True},
                note=backup_info.get("note", ""))
    elif action_id == "apt-cache-clean":
        before = cache_inventory()["apt_archives_bytes"]
        rc, _out, err = runner(_admin_argv(["apt-get", "clean"]))
        if rc != 0:
            raise PerfError(f"apt-get clean failed: "
                            f"{(err or '').strip()[:200]}")
        freed = before - cache_inventory()["apt_archives_bytes"]
        result.update({"freed_bytes": max(freed, 0)})
        _record(action_id, {}, {"freed_bytes": max(freed, 0)},
                note="Cache regenerates on demand (re-download).")
    elif action_id == "journal-vacuum":
        days = int(params.get("days", 7))
        if days < 1 or days > 365:
            raise PerfError("days must be between 1 and 365.")
        rc, out, err = runner(_admin_argv(
            ["journalctl", f"--vacuum-time={days}d"]))
        if rc != 0:
            raise PerfError(f"journalctl vacuum failed: "
                            f"{(err or out).strip()[:200]}")
        _record(action_id, {"days": days}, {},
                note="Old journal entries were aged out.")
        result["output"] = out.strip()[-500:]
    elif action_id == "thumbnail-clean":
        thumb_dir = cache_home() / "thumbnails"
        before = _dir_size(thumb_dir)
        removed = 0
        if thumb_dir.is_dir():
            for child in list(thumb_dir.iterdir()):
                try:
                    if child.is_dir():
                        shutil.rmtree(child)
                    else:
                        child.unlink()
                    removed += 1
                except OSError:
                    continue
        result.update({"freed_bytes": before, "entries_removed": removed})
        _record(action_id, {}, {"freed_bytes": before},
                note="Thumbnails regenerate on demand.")
    elif action_id == "kwin-reduce-effects":
        if not _which("gdbus"):
            raise PerfError("gdbus is not installed; cannot talk to KWin.")
        unloaded = []
        for effect in _KWIN_EFFECTS:
            ok, err = _gdbus_effect("unloadEffect", effect, runner)
            if ok:
                unloaded.append(effect)
            else:
                result.setdefault("warnings", []).append(
                    f"{effect}: {err[:120]}")
        if not unloaded:
            raise PerfError("No KWin effects could be unloaded "
                            "(is a KDE Plasma session running?). "
                            + "; ".join(result.get("warnings", [])))
        result["unloaded"] = unloaded
        _record(action_id, {"effects": unloaded}, {"effects": unloaded})
    return result


def revert_optimization(action_id, confirm=False, runner=_run):
    opt = optimization_by_id(action_id)
    _require_confirm(confirm, f"reverting optimization '{opt['title']}'")
    entry = _pop_record(action_id)
    if entry is None:
        raise PerfError(f"No recorded application of '{action_id}' "
                        "in this user's state; nothing to revert.")
    params = entry.get("params", {})
    result = {"action": action_id, "reverted": True}
    if action_id == "power-profile":
        previous = entry.get("previous") or "balanced"
        if previous not in PROFILES:
            previous = "balanced"
        _rc, _out, err = runner(["powerprofilesctl", "set", previous]) \
            if _which("powerprofilesctl") else (1, "", "missing")
        if _rc != 0:
            raise PerfError(f"Reverting profile failed: {err[:200]}")
        result["profile"] = previous
    elif action_id == "disable-autostart":
        result.update(set_startup_enabled(params.get("app_id", ""), True,
                                          confirm=True))
    elif action_id == "disable-user-service":
        result.update(set_service_enabled(params.get("unit", ""), True,
                                          scope="user", confirm=True,
                                          runner=runner))
    elif action_id == "disable-system-service":
        result.update(set_service_enabled(params.get("unit", ""), True,
                                          scope="system", confirm=True,
                                          runner=runner))
    elif action_id == "kwin-reduce-effects":
        for effect in params.get("effects", []):
            ok, _err = _gdbus_effect("loadEffect", effect, runner)
            result.setdefault("reloaded", []).append(
                effect if ok else f"{effect} (failed)")
    else:  # cache cleanups: nothing to restore, by design
        result["note"] = ("This cleanup deleted regenerable cache; "
                          "there is nothing to restore. " +
                          (entry.get("note") or ""))
    return result


# --------------------------------------------------------------------------- #
# Diagnostics (§13: explain, never auto-act)
# --------------------------------------------------------------------------- #
def _finding(severity, title, detail, recommendation, action_id=None):
    return {"severity": severity, "title": title, "detail": detail,
            "recommendation": recommendation, "action_id": action_id}


def diagnose(ov=None, rates=None, boot=None, processes=None):
    """Rule-based findings over measured snapshots. Explanations only."""
    ov = ov or overview()
    findings = []
    mem = ov.get("memory", {})
    pressure = (ov.get("pressure") or {}).get("memory") or {}
    psi_some = (pressure.get("some") or {}).get("avg10")

    if psi_some is not None and psi_some >= 20:
        findings.append(_finding(
            "warning", "Memory pressure detected",
            f"Kernel memory pressure (PSI some avg10) is "
            f"{psi_some:.1f}%. Processes are stalling on memory.",
            "Close memory-heavy applications or add RAM. Dayo does "
            "not clear caches aggressively — see the swappiness "
            "review entry for why kernel settings are left alone.",
            "swappiness-review"))
    elif mem.get("used_pct", 0) >= 90 and mem.get("swap_used_pct", 0) >= 25:
        findings.append(_finding(
            "warning", "RAM nearly full with heavy swap use",
            f"RAM used {mem['used_pct']:.0f}%, swap used "
            f"{mem.get('swap_used_pct', 0):.0f}%.",
            "Close unused applications; consider more RAM if this "
            "is routine.", "swappiness-review"))
    if mem.get("swap_used_pct", 0) >= 50:
        findings.append(_finding(
            "info", "Swap is half or more full",
            f"Swap used {mem['swap_used_pct']:.0f}%.",
            "Normal under memory pressure; persistent full swap "
            "usually means RAM is undersized for the workload."))

    if rates:
        cpu_pct = rates.get("cpu_pct", 0)
        if cpu_pct >= 85:
            top = (rates.get("processes") or [{}])[0]
            findings.append(_finding(
                "warning", "Sustained high CPU usage",
                f"CPU averaged {cpu_pct:.0f}% busy over the sample. "
                f"Top process: {top.get('command', '?')} "
                f"({top.get('cpu_pct', 0):.1f}%).",
                "Check the Processes tab; close or restart the "
                "offending application if it is stuck. Performance "
                "Center never kills processes automatically."))
        for dev, info in (rates.get("disks") or {}).items():
            if info["busy_pct"] >= 85:
                findings.append(_finding(
                    "warning", f"Storage device {dev} is saturated",
                    f"{dev} was {info['busy_pct']:.0f}% busy during "
                    f"the sample (read {info['read_bps'] / 1e6:.1f} "
                    f"MB/s, write {info['write_bps'] / 1e6:.1f} MB/s).",
                    "Look for large copies/indexing; check disk "
                    "health in Device Manager (SMART)."))

    freq = ov.get("cpu_freq") or {}
    if freq.get("current_mhz_avg") and freq.get("max_mhz") and rates \
            and rates.get("cpu_pct", 0) >= 70:
        ratio = freq["current_mhz_avg"] / freq["max_mhz"]
        if ratio < 0.6:
            findings.append(_finding(
                "warning", "Possible thermal throttling",
                f"CPU busy {rates['cpu_pct']:.0f}% but running at "
                f"{ratio:.0%} of max frequency "
                f"({freq['current_mhz_avg']:.0f} of "
                f"{freq['max_mhz']:.0f} MHz).",
                "Check vents/fans and the Thermal tab; clean dust "
                "and allow airflow. Do not raise limits manually."))

    for temp in ov.get("temperatures") or []:
        c = temp["celsius"]
        if c >= 105:
            findings.append(_finding(
                "critical", f"Critical temperature: {temp['source']}",
                f"{temp['label']} reports {c:.0f}°C.",
                "Shut down heavy work immediately, check cooling, "
                "and do not run benchmarks until temperatures "
                "normalize."))
        elif c >= 90:
            findings.append(_finding(
                "warning", f"High temperature: {temp['source']}",
                f"{temp['label']} reports {c:.0f}°C.",
                "Check airflow/fan; sustained heat shortens "
                "hardware life and triggers throttling."))

    for gpu in ov.get("gpus") or []:
        renderers = gpu.get("renderers") or {}
        renderer = (renderers.get("renderer") or "").lower()
        if "llvmpipe" in renderer or "softpipe" in renderer:
            findings.append(_finding(
                "warning", "Hardware acceleration appears inactive",
                f"GPU {gpu.get('vendor')} reports software "
                f"rendering ({renderers.get('renderer')}).",
                "Install the correct graphics driver from Device "
                "Manager → Driver Center; compositing will be "
                "slow until then."))

    for bat in (ov.get("battery") or {}).get("batteries") or []:
        health = bat.get("health_pct")
        if health is not None and health < 80:
            findings.append(_finding(
                "info", f"Battery health worn ({bat['name']})",
                f"Estimated full-charge capacity is "
                f"{health:.0f}% of design.",
                "Software settings cannot restore battery health; "
                "plan a replacement if runtime is too short."))

    boot = boot if boot is not None else ov.get("boot")
    if boot and boot.get("available"):
        for slow in (boot.get("slowest_services") or [])[:3]:
            if slow["seconds"] >= 5.0:
                findings.append(_finding(
                    "info", f"Slow boot service: {slow['service']}",
                    f"Took {slow['seconds']:.1f}s during boot.",
                    "If optional, it can be disabled in the "
                    "Startup & Services tab (essentials are "
                    "protected).", "disable-system-service"))

    procs = processes if processes is not None else \
        (rates or {}).get("processes")
    if procs is not None and len(procs) >= 800:
        findings.append(_finding(
            "info", "Very many processes",
            f"{len(procs)} processes are running (top list shown; "
            "full count from /proc).",
            "Review the Processes tab for runaway/background apps "
            "you no longer need."))
    return findings


# --------------------------------------------------------------------------- #
# Benchmarks (§15: repeatable, raw numbers, before/after compare)
# --------------------------------------------------------------------------- #
def bench_storage(directory=None, size_mb=16):
    size = size_mb * 1024 * 1024
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        path = Path(tmp) / "dayo-perf-bench.bin"
        chunk = os.urandom(min(size, 4 * 1024 * 1024))
        start = time.perf_counter()
        with open(path, "wb") as fh:
            remaining = size
            while remaining > 0:
                fh.write(chunk[:remaining])
                remaining -= len(chunk)
            fh.flush()
            os.fsync(fh.fileno())
        write_s = max(time.perf_counter() - start, 1e-9)
        start = time.perf_counter()
        read_total = 0
        with open(path, "rb") as fh:
            while True:
                block = fh.read(1024 * 1024)
                if not block:
                    break
                read_total += len(block)
        read_s = max(time.perf_counter() - start, 1e-9)
    return {"size_mb": size_mb, "write_mib_s": size / write_s / 1048576,
            "read_mib_s": read_total / read_s / 1048576}


def bench_app_startup(command, runs=5):
    if not command or not _which(command[0]):
        raise PerfError(f"Startup benchmark command not found: "
                        f"{command[0] if command else '(empty)'}")
    samples = []
    for _ in range(max(runs, 1)):
        start = time.perf_counter()
        _rc, _out, _err = _run(command, timeout=60)
        samples.append((time.perf_counter() - start) * 1000.0)
    return {"command": " ".join(command), "runs": len(samples),
            "median_ms": statistics.median(samples),
            "min_ms": min(samples), "max_ms": max(samples)}


def run_benchmarks(label="", idle_seconds=2.0, startup_command=None,
                   runner=_run):
    measured = measure(seconds=idle_seconds)
    rates = measured["rates"]
    mem = parse_meminfo(_read(proc_root() / "meminfo", "") or "")
    result = {
        "label": label or "benchmark",
        "at": _now_iso(),
        "host": {
            "cpu": _cpu_model(_devices()),
            "logical_cpus": os.cpu_count(),
            "memory_total_bytes": mem.get("total_bytes"),
        },
        "idle": {
            "cpu_pct": rates["cpu_pct"],
            "memory_used_bytes": mem.get("used_bytes"),
            "memory_used_pct": mem.get("used_pct"),
            "process_count": measured["second"]["process_count"],
            "sample_seconds": rates["interval_seconds"],
        },
        "storage_tmp": bench_storage(),
        "boot": boot_analysis(runner),
    }
    cmd = startup_command or ["/usr/bin/true"]
    try:
        result["app_startup"] = bench_app_startup(cmd)
    except PerfError as exc:
        result["app_startup"] = {"error": str(exc)}
    return result


def save_benchmark(path, data):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2) + "\n")
    return str(target)


def load_benchmark(path):
    return json.loads(Path(path).read_text())


def compare_benchmarks(before, after):
    """Delta report; lower is better except storage throughput."""
    def delta(key_a, key_b, loader):
        a, b = loader(before), loader(after)
        if a is None or b is None:
            return {"before": a, "after": b, "delta_pct": None}
        pct = (100.0 * (b - a) / a) if a else None
        return {"before": a, "after": b, "delta_pct": pct}

    boot_b = (before.get("boot") or {}).get("times_seconds", {})
    boot_a = (after.get("boot") or {}).get("times_seconds", {})
    total_b = boot_b.get("Total time") or boot_b.get("Startup finished")
    total_a = boot_a.get("Total time") or boot_a.get("Startup finished")
    return {
        "idle_cpu_pct": delta("idle_cpu", None,
                              lambda d: (d.get("idle") or {}).get("cpu_pct")),
        "idle_memory_bytes": delta(None, None, lambda d:
                                   (d.get("idle") or {}).get(
                                       "memory_used_bytes")),
        "app_startup_ms": delta(None, None, lambda d:
                                (d.get("app_startup") or {}).get(
                                    "median_ms")),
        "storage_write_mib_s": delta(None, None, lambda d:
                                     (d.get("storage_tmp") or {}).get(
                                         "write_mib_s")),
        "storage_read_mib_s": delta(None, None, lambda d:
                                    (d.get("storage_tmp") or {}).get(
                                        "read_mib_s")),
        "boot_total_s": {"before": total_b, "after": total_a,
                         "delta_pct": (100.0 * (total_a - total_b) / total_b
                                       if total_b and total_a else None)},
    }
