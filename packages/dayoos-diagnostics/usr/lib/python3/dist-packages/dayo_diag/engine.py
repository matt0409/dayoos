"""Diagnostics engine façade (Phase 27).

Synthesis only: delegations to Performance (measure/
meminfo), Maintenance (health checks/crash/logs/
notify), Devices (PCI/GPU inventory) and Files
(storage volumes/SMART) are loaded lazily with the
repo dev-tree fallback and always labelled by source.
Native /proc + /sys readers cover the rest. Dashboard
areas use normal/warning/critical/unknown/
not_supported with evidence; overall = worst known.
AI intents separate verified facts from possible
causes and never execute changes.
"""

import json
import re
import sys
import time
from pathlib import Path

from . import (alerts, audit, boot, config as _cfg,
               crash, health, logs, processes,
               reports, sensors, services, sysinfo)

ENGINE_NAME = "dayo-diagnostics"
ENGINE_VERSION = "1.0.0"
GiB = 1024 ** 3


def _lazy(pkg, mod, dirname):
    try:
        import importlib
        return importlib.import_module(f"{pkg}.{mod}")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / dirname / "usr" / "lib" \
            / "python3" / "dist-packages"
        if (cand / pkg).is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    f"{pkg}.{mod}")
            except Exception:  # noqa: BLE001
                return None
    return None


def _area(status, detail, evidence="", source=""):
    return {"status": status, "detail": detail,
            "evidence": evidence, "source": source}


def _meminfo():
    perf = _lazy("dayo_perf", "engine",
                 "dayoos-performance")
    if perf is not None and hasattr(perf, "meminfo"):
        try:
            return perf.meminfo(), "performance-center"
        except Exception:  # noqa: BLE001
            pass
    out = {}
    keys = {"MemTotal": "total_bytes",
            "MemAvailable": "available_bytes",
            "MemFree": "free_bytes",
            "Buffers": "buffers_bytes",
            "Cached": "cached_bytes",
            "SwapTotal": "swap_total_bytes",
            "SwapFree": "swap_free_bytes"}
    try:
        text = Path("/proc/meminfo").read_text(
            errors="replace")
    except OSError:
        text = ""
    for line in text.splitlines():
        m = re.match(r"(\w+):\s+(\d+)\s*kB", line)
        if m and m.group(1) in keys:
            out[keys[m.group(1)]] = int(m.group(2)) * 1024
    total = out.get("total_bytes") or 0
    avail = out.get("available_bytes", 0)
    out["used_bytes"] = max(total - avail, 0)
    out["used_pct"] = round(
        100.0 * out["used_bytes"] / total, 1) \
        if total else 0.0
    swap_total = out.get("swap_total_bytes", 0)
    swap_used = swap_total - out.get(
        "swap_free_bytes", swap_total)
    out["swap_used_bytes"] = max(swap_used, 0)
    out["swap_used_pct"] = round(
        100.0 * out["swap_used_bytes"] / swap_total, 1) \
        if swap_total else 0.0
    return out, "proc-meminfo"


def _volumes():
    files = _lazy("dayo_files", "storage",
                  "dayoos-files")
    if files is not None and hasattr(files, "volumes"):
        try:
            vols = files.volumes()
            warnings = []
            if hasattr(files, "low_space_warnings"):
                try:
                    warnings = files.low_space_warnings(vols)
                except Exception:  # noqa: BLE001
                    warnings = []
            return vols, warnings, "phase26-storage"
        except Exception:  # noqa: BLE001
            pass
    return [], [], "unavailable"


def _gpus():
    devices = _lazy("dayo_devices", "engine",
                    "dayoos-devices")
    if devices is not None and hasattr(devices, "gpus"):
        try:
            return devices.gpus(), \
                "device-manager"
        except Exception:  # noqa: BLE001
            pass
    return None, "unavailable"


def dashboard(state=None, runner=None):
    state = state or _cfg.load_state()
    th = state.get("thresholds") or {}
    host = sysinfo.host_info()
    uptime = sysinfo.uptime_info()
    load = sysinfo.load_average()
    model = sysinfo.cpu_model()
    mem, mem_source = _meminfo()
    psi = sysinfo.psi_pressure()
    bat = sysinfo.batteries()
    sens = sensors.all_sensors()
    hottest = sensors.hottest_readings(sens)
    vols, low_warn, vol_source = _volumes()
    failed = services.failed_units(runner=runner)
    boot_data = boot.boot_times(runner=runner)
    journal_err = logs.query_journal(
        priority="err", boot=True, lines=50,
        runner=runner)
    crashes = crash.analyze(runner=runner)
    gpus, gpu_source = _gpus()
    ifcs = sysinfo.net_interfaces()

    areas = {}

    # CPU
    cores = model.get("logical_cpus") or 0
    load1 = load.get("load1")
    if load1 is None or not cores:
        areas["cpu"] = _area(
            "unknown", "load average unavailable",
            "", "proc-loadavg")
    else:
        ratio = load1 / cores
        warn = th.get("load_warn_per_cpu", 1.5)
        status = "warning" if ratio > warn else "normal"
        areas["cpu"] = _area(
            status,
            f"load1 {load1:.2f} on {cores} CPUs "
            f"({ratio:.2f}/core); "
            f"{model.get('model') or 'model unknown'}",
            f"load1={load1} cores={cores}",
            "proc-loadavg/cpuinfo")

    # Memory
    used_pct = mem.get("used_pct")
    psi_mem = (psi.get("pressure") or {}).get("memory")
    psi_some = ((psi_mem or {}).get("some") or {}).get(
        "avg10")
    if used_pct is None:
        areas["memory"] = _area(
            "unknown", "memory info unavailable", "",
            mem_source)
    else:
        status = "normal"
        if used_pct >= th.get("memory_critical_pct", 95):
            status = "critical"
        elif used_pct >= th.get("memory_warn_pct", 85):
            status = "warning"
        if psi_some is not None and psi_some >= 10:
            status = "critical"
        detail = (f"used {used_pct:.1f}% "
                  f"({mem.get('used_bytes', 0) / GiB:.1f} GiB"
                  f" of {mem.get('total_bytes', 0) / GiB:.1f} GiB)"
                  f", swap {mem.get('swap_used_pct', 0)}%")
        if psi_some is not None:
            detail += f", PSI some.avg10={psi_some}%"
        areas["memory"] = _area(
            status, detail,
            f"used_pct={used_pct}", mem_source)

    # GPU
    if gpus:
        areas["gpu"] = _area(
            "normal",
            f"{len(gpus.get('gpus', gpus) if isinstance(gpus, dict) else gpus)} GPU device(s) via Device Manager",
            "", gpu_source)
    else:
        areas["gpu"] = _area(
            "unknown",
            "no GPU inventory available (Device "
            "Manager/lspci path returned nothing)",
            "", gpu_source)

    # Storage
    if vols:
        status = "warning" if low_warn else "normal"
        areas["storage"] = _area(
            status,
            f"{len(vols)} mount(s); "
            + ("; ".join(w.get("message") or w.get("warning") or "low space"
                         for w in low_warn)
               if low_warn else "no low-space volumes"),
            "", vol_source)
    else:
        areas["storage"] = _area(
            "unknown", "volume inventory unavailable",
            "", vol_source)

    # Network
    if ifcs.get("available"):
        up = [i for i in ifcs["interfaces"] if i["is_up"]]
        areas["network"] = _area(
            "normal" if up else "warning",
            f"{len(up)}/{len(ifcs['interfaces'])} "
            f"interface(s) up: "
            + ", ".join(i["name"] for i in up) or "none",
            "", "sys-class-net")
    else:
        areas["network"] = _area(
            "unknown", "net interfaces unavailable",
            "", "sys-class-net")

    # Battery
    if bat.get("batteries"):
        b = bat["batteries"][0]
        pct = b.get("capacity_pct")
        if pct is not None and pct <= th.get(
                "battery_critical_pct", 10):
            status = "critical"
        elif pct is not None and pct <= th.get(
                "battery_warn_pct", 20):
            status = "warning"
        else:
            status = "normal"
        areas["battery"] = _area(
            status,
            f"{b['name']}: {pct}% {b.get('status')}",
            "", "power_supply-sysfs")
    else:
        areas["battery"] = _area(
            "not_supported",
            bat.get("detail") or "no battery",
            "", "power_supply-sysfs")

    # Temperatures
    if hottest:
        worst = max(hottest, key=lambda r: r["celsius"])
        crit = worst.get("crit_celsius") \
            or th.get("temp_critical_c", 95)
        if worst["celsius"] >= crit:
            status = "critical"
        elif worst["celsius"] >= th.get("temp_warn_c", 80):
            status = "warning"
        else:
            status = "normal"
        areas["temperatures"] = _area(
            status,
            f"{worst['label']} {worst['celsius']}C "
            f"({worst['source']})", "", "hwmon/thermal")
    else:
        areas["temperatures"] = _area(
            "unknown",
            sens.get("detail")
            or "no sensor readings", "",
            "hwmon/thermal")

    # Services
    if failed.get("available"):
        count = failed.get("failed_count", 0)
        areas["services"] = _area(
            "critical" if count else "normal",
            f"{count} failed unit(s)", "", "systemd")
    else:
        areas["services"] = _area(
            "unknown",
            failed.get("detail")
            or "service state unavailable", "",
            "systemd")

    # Boot
    if boot_data.get("available"):
        total = boot_data.get("total_s")
        areas["boot"] = _area(
            "normal",
            f"last boot total {total}s "
            f"(kernel {boot_data.get('kernel_s')}s, "
            f"userspace {boot_data.get('userspace_s')}s)",
            "", "systemd-analyze")
    else:
        areas["boot"] = _area(
            "unknown",
            boot_data.get("detail")
            or "boot timings unavailable",
            f"uptime={uptime.get('uptime_seconds')}s",
            "systemd-analyze/uptime")

    # Errors / crashes
    err_count = journal_err.get("count", 0) \
        if journal_err.get("available") else None
    crash_count = crashes.get("count", 0)
    if err_count is None and not crash_count:
        areas["errors"] = _area(
            "unknown",
            "journal error query unavailable and no "
            "crash entries readable", "", "journald")
    else:
        status = "warning" if (err_count or 0) >= 10 \
            or crash_count else "normal"
        areas["errors"] = _area(
            status,
            f"{err_count} error-priority journal "
            f"entr(ies) (latest 50), {crash_count} "
            f"crash entr(ies)", "", "journald/crash")

    overall = _cfg.worst_status(
        [a["status"] for a in areas.values()])
    return {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z",
                            time.gmtime()),
        "overall": overall,
        "areas": areas,
        "host": host, "uptime": uptime,
        "load": load, "cpu_model": model,
        "memory": mem, "memory_source": mem_source,
        "psi": psi, "battery": bat,
        "sensors_available": sens.get("any_available"),
        "unknown_areas": [
            name for name, a in areas.items()
            if a["status"] in ("unknown",
                               "not_supported")],
        "note": "overall = worst verified status; "
                "unknown areas are listed, never "
                "counted as healthy",
    }


def monitor(window=1.0, runner=None):
    """Two-sample rates: CPU total+per-core, network,
    top processes. Perf micro-measure delegated when
    importable; disk rates included then too."""
    perf = _lazy("dayo_perf", "engine",
                 "dayoos-performance")
    cpu_before = sysinfo.cpu_snapshot()
    net_before = sysinfo.netdev_counters()
    proc_before = processes.list_processes()["processes"]
    time.sleep(max(window, 0.05))
    cpu_after = sysinfo.cpu_snapshot()
    net_after = sysinfo.netdev_counters()
    proc_after = processes.list_processes()["processes"]
    cpu = sysinfo.cpu_percents(cpu_before, cpu_after)
    net = sysinfo.net_rates(net_before, net_after, window)
    proc_rates = processes.cpu_rates(
        proc_before, proc_after, window)
    result = {
        "window_seconds": window,
        "cpu": cpu, "network": net,
        "top_processes": proc_rates[:15],
        "process_count": len(proc_after),
        "via": "local-/proc",
        "detail": "rates over the sampling window; "
                  "no daemon is running",
    }
    if perf is not None and hasattr(perf, "measure"):
        try:
            measured = perf.measure(seconds=max(window, 0.05))
            rates = measured.get("rates") or {}
            result["perf_disk_rates"] = rates.get("disks")
            result["perf_cpu_pct"] = rates.get("cpu_pct")
            result["via"] = "performance-center+local"
        except Exception:  # noqa: BLE001
            pass
    return result


def hardware(runner=None):
    devices = _lazy("dayo_devices", "engine",
                    "dayoos-devices")
    out = {"sources": []}
    if devices is not None:
        for name in ("pci_devices", "gpus"):
            fn = getattr(devices, name, None)
            if fn:
                try:
                    out[name] = fn()
                    out["sources"].append(
                        f"device-manager:{name}")
                except Exception as exc:  # noqa: BLE001
                    out[f"{name}_error"] = str(exc)
    out["dmi"] = sysinfo.host_info()
    out["batteries"] = sysinfo.batteries()
    out["net_interfaces"] = sysinfo.net_interfaces()
    out["usb_note"] = (
        "USB inventory via Device Manager / lsusb "
        "when present (ISO ships usbutils)")
    out["lspci_present"] = bool(
        __import__("shutil").which("lspci"))
    out["lsusb_present"] = bool(
        __import__("shutil").which("lsusb"))
    if not out["sources"]:
        out["detail"] = "device inventory engines " \
                        "unavailable here; /sys data " \
                        "above is still live"
    return out


_ERROR_TABLE = [
    ("no space left", "The filesystem is full.",
     "Free space via Storage Center cleanup preview; "
     "Dayo will not delete your files."),
    ("out of memory", "The kernel ran out of memory "
     "and may have killed a process.",
     "Check Process Manager memory ranking; close "
     "heavy apps."),
    ("segfault", "An application crashed (invalid "
     "memory access).",
     "Reproduce once and check crash analysis; update "
     "the app."),
    ("permission denied", "Access was refused by "
     "ownership/permissions.",
     "Check the file/service owner; do not chmod "
     "system paths."),
    ("failed with result", "A systemd service exited "
     "with an error.",
     "Open Services and read that unit's journal."),
    ("input/output error", "A device reported an I/O "
     "error — possible failing media.",
     "Back up important files; check disk health."),
    ("read-only file system", "The volume is mounted "
     "read-only.",
     "Writes will fail until remounted read-write."),
    ("command not found", "The program is not "
     "installed or not on PATH.",
     "Install it via App Center; check spelling."),
    ("connection refused", "The target host refused "
     "the connection (nothing listening or firewalled).",
     "Check the service is running and the port/host "
     "are right."),
    ("name or service not known", "DNS lookup failed.",
     "Check network connectivity and DNS settings in "
     "Network Center."),
    ("timed out", "The operation exceeded its time "
     "limit (slow or unreachable target).",
     "Retry; check network/device health."),
]


def explain_error(text):
    low = (text or "").lower()
    maint = _lazy("dayo_maint", "diagnostics",
                  "dayoos-maintenance")
    if maint is not None and hasattr(maint, "explain"):
        try:
            explained = maint.explain(text)
            if isinstance(explained, dict) \
                    and explained.get("explanation"):
                return {
                    "matched": explained.get("matched"),
                    "explanation": explained[
                        "explanation"],
                    "suggestion": explained.get(
                        "suggestion", ""),
                    "source": "maintenance-center",
                    "note": "explanation only — "
                            "nothing was changed"}
        except Exception:  # noqa: BLE001
            pass
    for needle, explanation, suggestion in _ERROR_TABLE:
        if needle in low:
            return {"matched": needle,
                    "explanation": explanation,
                    "suggestion": suggestion,
                    "source": "built-in",
                    "note": "explanation only — "
                            "nothing was changed"}
    return {"matched": None,
            "explanation": "Unrecognized error text.",
            "suggestion": "Search the Log Center for "
                          "the surrounding lines; "
                          "check disk space, "
                          "permissions and service "
                          "state.",
            "source": "built-in",
            "note": "explanation only"}


def handle_intent(text, runner=None):
    low = (text or "").lower()
    facts, causes = [], []
    if "slow" in low or "sluggish" in low:
        snap = dashboard(runner=runner)
        top = processes.measure_processes(
            window=0.5)["processes"][:5]
        facts.append(
            f"CPU load1={snap['load'].get('load1')}, "
            f"memory used "
            f"{(snap.get('memory') or {}).get('used_pct')}%")
        for p in top:
            if p.get("cpu_pct"):
                facts.append(
                    f"{p['comm']} (pid {p['pid']}) "
                    f"using {p['cpu_pct']}% CPU")
        psi = snap.get("psi") or {}
        if (psi.get("pressure") or {}).get("memory"):
            facts.append("PSI memory pressure is "
                         "reported by the kernel")
            causes.append("memory pressure can make "
                          "everything feel slow")
        if snap["areas"]["cpu"]["status"] == "warning":
            causes.append("sustained CPU load above "
                          "1.5/core (see top processes)")
        if snap["areas"]["storage"]["status"] \
                == "warning":
            causes.append("a nearly-full disk can slow "
                          "the system")
        return {"intent": "why_slow", "facts": facts,
                "possible_causes": causes,
                "executed": True,
                "note": "read-only diagnosis; nothing "
                        "was changed"}
    if "cpu usage high" in low or "cpu is high" in low:
        top = processes.measure_processes(
            window=0.5)["processes"][:10]
        return {"intent": "cpu_high",
                "top_processes": [
                    {"pid": p["pid"], "comm": p["comm"],
                     "cpu_pct": p.get("cpu_pct"),
                     "owner": p.get("owner")}
                    for p in top],
                "executed": True,
                "note": "measured over 0.5s; use "
                        "Process Manager to act"}
    if "failed" in low and "service" in low:
        failed = services.failed_units(runner=runner)
        return {"intent": "failed_services",
                "available": failed.get("available"),
                "failed": failed.get("units") or [],
                "count": failed.get("failed_count", 0),
                "detail": failed.get("detail"),
                "executed": True}
    if "disk health" in low or "storage health" in low:
        vols, warn, _src = _volumes()
        return {"intent": "disk_health",
                "executed": True,
                "low_space": warn, "volumes": vols,
                "smart_via": "Phase 26 Storage Center "
                             "per-device SMART (unknown "
                             "when tools absent)"}
    if "internet" in low or "network" in low \
            and "disconnect" in low:
        ifcs = sysinfo.net_interfaces()
        route = ""
        try:
            route = Path("/proc/net/route").read_text(
                errors="replace")[:400]
        except OSError:
            pass
        resolv = ""
        try:
            resolv = Path("/etc/resolv.conf").read_text(
                errors="replace")[:400]
        except OSError:
            pass
        return {"intent": "network_state",
                "interfaces": ifcs.get("interfaces"),
                "route_present": bool(route),
                "resolv_conf_excerpt": resolv,
                "executed": True,
                "note": "interface/kernel view; use "
                        "Network Center for connection "
                        "management"}
    if "boot" in low:
        return {"intent": "boot_performance",
                **boot.boot_report(runner=runner),
                "executed": True}
    if "health" in low:
        return {"intent": "health_check",
                **health.run_health_check(
                    runner=runner, save=False),
                "executed": True}
    if "explain" in low:
        return {"intent": "explain", "executed": False,
                **explain_error(text)}
    if "report" in low:
        payload = build_report_payload(runner=runner)
        report = reports.build_report(payload)
        preview = reports.render(report, "txt")
        return {"intent": "diagnostic_report",
                "executed": False,
                "preview": preview["content"][:4000],
                "note": "preview only — export with "
                        "`dayo-diagnostics report --out` "
                        "after reviewing"}
    if "status" in low or "overview" in low \
            or "how is" in low:
        return {"intent": "status", "executed": True,
                "dashboard": dashboard(runner=runner)}
    return {"intent": "unknown", "executed": False,
            "detail": "supported: 'why is my computer "
                      "running slowly', 'why is my CPU "
                      "usage high', 'check my system "
                      "health', 'find failed system "
                      "services', 'check my disk "
                      "health', 'why is my internet "
                      "disconnected', 'analyze my boot "
                      "performance', 'explain this "
                      "error: <message>', 'generate a "
                      "diagnostic report'"}


def build_report_payload(runner=None):
    host = sysinfo.host_info()
    dash = dashboard(runner=runner)
    return {
        "_hostname": host.get("hostname"),
        "_kernel": host.get("kernel"),
        "os": host,
        "hardware": hardware(runner=runner),
        "boot": boot.boot_report(runner=runner),
        "services": services.list_units(runner=runner),
        "resources": {
            "dashboard": dash.get("areas"),
            "memory": dash.get("memory"),
            "psi": dash.get("psi"),
            "load": dash.get("load")},
        "storage": _volumes()[0],
        "network": sysinfo.net_interfaces(),
        "errors": {
            "journal_recent_errors": logs.query_journal(
                priority="err", lines=50,
                runner=runner),
            "crashes": crash.analyze(runner=runner),
            "kernel": logs.kernel_log(limit=100,
                                      runner=runner)},
        "findings": {
            "overall": dash.get("overall"),
            "unknown_areas": dash.get("unknown_areas"),
            "health": health.run_health_check(
                runner=runner, save=False)},
    }
