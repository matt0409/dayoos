"""Dayo System Information API (Phase 20, SDK §4).

Every function reads the live system: /etc/os-release,
/usr/share/dayoos/VERSION, /proc/cpuinfo, /proc/meminfo,
statvfs mounts, and (when importable) the Phase 9 Device
Manager inventory. Absent data returns None/empty with the
reason in `detail` — never invented values.
"""

import os
import platform
from pathlib import Path


def _read_kv(path):
    out = {}
    try:
        for line in Path(path).read_text(
                errors="ignore").splitlines():
            if "=" in line:
                key, _, value = line.partition("=")
                out[key.strip()] = value.strip().strip('"')
    except OSError:
        pass
    return out


def os_info(os_release_path="/etc/os-release",
            version_path="/usr/share/dayoos/VERSION"):
    release = _read_kv(os_release_path)
    dayo_version = None
    try:
        text = Path(version_path).read_text(
            errors="ignore").strip()
        if text:
            dayo_version = text.splitlines()[0].strip()
    except OSError:
        pass
    if dayo_version is None and release.get("ID") == "dayoos":
        dayo_version = release.get("VERSION_ID")
    return {
        "dayo_version": dayo_version,
        "os_release": release,
        "kernel": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "detail": (f"Dayo {dayo_version or 'unknown'} on "
                   f"{release.get('PRETTY_NAME', 'unknown OS')}"
                   if dayo_version else
                   "not a Dayo install (version file absent)"),
    }


def cpu_info(cpuinfo_path="/proc/cpuinfo"):
    model = None
    count = 0
    try:
        for line in Path(cpuinfo_path).read_text(
                errors="ignore").splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
            elif line.startswith("processor"):
                count += 1
    except OSError:
        pass
    if count == 0:
        count = os.cpu_count() or 0
    return {"model": model, "logical_cores": count,
            "detail": f"{model or 'unknown CPU'} x{count}"}


def memory_info(meminfo_path="/proc/meminfo"):
    info = {}
    try:
        for line in Path(meminfo_path).read_text(
                errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].endswith(":"):
                try:
                    info[parts[0][:-1]] = int(parts[1]) * 1024
                except ValueError:
                    continue
    except OSError:
        pass
    total = info.get("MemTotal")
    available = info.get("MemAvailable")
    return {
        "total_bytes": total, "available_bytes": available,
        "used_percent": (round((total - available) * 100
                               / total, 1)
                         if total and available is not None
                         else None),
        "detail": (f"{total // (1024**2)} MiB total"
                   if total else "meminfo unavailable"),
    }


def storage_info(mounts_path="/proc/mounts"):
    mounts = []
    try:
        for line in Path(mounts_path).read_text(
                errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and (parts[0].startswith("/dev")
                                    or parts[0] == "overlay"):
                if parts[1] not in mounts:
                    mounts.append(parts[1])
    except OSError:
        pass
    if "/" not in mounts:
        mounts.append("/")
    rows = []
    for mount in mounts:
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        if total <= 0:
            continue
        rows.append({
            "mountpoint": mount,
            "size_bytes": total, "free_bytes": free,
            "use_percent": round((total - free) * 100 / total),
        })
    return {"filesystems": rows, "count": len(rows),
            "detail": f"{len(rows)} filesystem(s) via statvfs"}


def hardware_info():
    """GPU/network/storage inventory via Device Manager when
    installed; otherwise honest minimal /sys+proc facts."""
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_devices import engine as dev  # noqa: PLC0415
        return {"source": "dayoos-devices",
                "gpus": dev.gpus(),
                "network": dev.network_interfaces(),
                "storage": dev.storage_devices(),
                "detail": "via Dayo Device Manager (Phase 9)"}
    except Exception as exc:  # noqa: BLE001
        return {"source": "proc-fallback", "gpus": [],
                "network": [], "storage": [],
                "detail": f"Device Manager unavailable: {exc}"}


def overview():
    return {"os": os_info(), "cpu": cpu_info(),
            "memory": memory_info(), "storage": storage_info(),
            "hardware": hardware_info(),
            "detail": "All values measured from this system."}
