"""Resource monitoring (Phase 29 §15).

Host metrics delegate to Phase 27 `dayo_diag.sysinfo`
when importable (labelled by source), with /proc
fallbacks. VM metrics parse real `virsh domstats`
output; container metrics parse real runtime `stats`
JSON. Anything that cannot be measured on this host
is reported as `unavailable` with the reason — values
are never invented.
"""

import json
import re
import sys
from pathlib import Path

from . import audit, caps, containers as _ct, proc as _proc

UNAVAILABLE = "unavailable"


def _diag_sysinfo():
    try:
        import importlib
        return importlib.import_module(
            "dayo_diag.sysinfo")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] \
            / "dayoos-diagnostics" / "usr" / "lib" \
            / "python3" / "dist-packages"
        if (cand / "dayo_diag").is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    "dayo_diag.sysinfo")
            except Exception:  # noqa: BLE001
                return None
    return None


def host_snapshot():
    diag = _diag_sysinfo()
    source = "dayo-diagnostics" if diag else "/proc"
    load = None
    if diag is not None:
        try:
            load = diag.load_average()
        except Exception:  # noqa: BLE001
            load = None
    if load is None:
        try:
            parts = Path("/proc/loadavg").read_text() \
                .split()
            load = {"load1": float(parts[0]),
                    "load5": float(parts[1]),
                    "load15": float(parts[2])}
        except (OSError, ValueError, IndexError):
            load = None
    mem = caps.parse_meminfo(
        _read("/proc/meminfo"))
    host = caps.host_resources()
    return {
        "source": source,
        "cpus": host.get("cpus"),
        "mem_total_mib": mem.get("mem_total_mib"),
        "mem_available_mib": mem.get(
            "mem_available_mib"),
        "load": load or UNAVAILABLE,
        "kernel": host.get("kernel"),
        "machine": host.get("machine"),
    }


def _read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def parse_domstats(text):
    """Parse `virsh domstats` key=value output."""
    entry = {}
    blocks = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("Domain:"):
            if entry:
                blocks.append(entry)
            raw_name = line.split(":", 1)[1].strip()
            entry = {"name": raw_name.strip("'\"")}
            continue
        match = re.match(r"^([\w.\-]+)=(.+)$", line)
        if match:
            entry[match.group(1)] = match.group(2) \
                .strip()
    if entry:
        blocks.append(entry)
    out = []
    for block in blocks:
        def _num(key):
            raw = block.get(key)
            try:
                return int(raw) if raw is not None \
                    else None
            except ValueError:
                return None

        cpu_time = _num("cpu.time")
        out.append({
            "name": block.get("name", "?"),
            "state": block.get("state", UNAVAILABLE),
            "cpu_time_ns": cpu_time,
            "vcpu_count": _num("vcpu.count"),
            "balloon_current_mib": (
                round(_num("balloon.current") / 1048576)
                if _num("balloon.current") else None),
            "balloon_maximum_mib": (
                round(_num("balloon.maximum") / 1048576)
                if _num("balloon.maximum") else None),
            "net_rx_bytes": _num("net.count") and None,
            "raw": {k: v for k, v in block.items()
                    if k != "name"},
        })
    return out


def vm_stats(name=None, runner=None):
    virsh = _proc.which("virsh")
    if not virsh and runner is None:
        return {"available": False,
                "detail": "virsh not installed",
                "vms": []}
    from . import config as _cfg
    uri = _cfg.load_state().get("virsh_uri",
                                "qemu:///session")
    args = [virsh or "virsh", "-c", uri, "domstats"]
    if name:
        args.append(name)
    else:
        args.append("--all")
    try:
        rc, out, err = _proc.run(args, timeout=60,
                                 runner=runner)
    except _proc.ProcError as exc:
        return {"available": False,
                "detail": str(exc), "vms": []}
    if rc != 0:
        return {"available": False,
                "detail": (err or out).strip()[:300],
                "vms": []}
    return {"available": True,
            "vms": parse_domstats(out)}


def parse_stats_json(text):
    rows = []
    stripped = (text or "").strip()
    if not stripped:
        return rows
    try:
        data = json.loads(stripped)
        if isinstance(data, list):
            return data
        return [data]
    except ValueError:
        pass
    for line in stripped.splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def normalize_container_stats(rows):
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        out.append({
            "name": row.get("Name") or row.get("ID", "")[:12],
            "cpu_percent": row.get("CPUPerc"),
            "mem_usage": row.get("MemUsage"),
            "mem_percent": row.get("MemPerc", ""),
            "net_io": row.get("NetIO", ""),
            "block_io": row.get("BlockIO", ""),
            "pids": row.get("PIDs"),
        })
    return out


def container_stats(runner=None):
    try:
        rt, binary = _ct._runtime_bin_for(runner)
    except _ct.ContainerError as exc:
        return {"available": False, "detail": str(exc),
                "containers": []}
    try:
        rc, out, err = _proc.run(
            [binary, "stats", "--no-stream",
             "--format", "json"], timeout=120,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False,
                "detail": str(exc), "containers": []}
    if rc != 0:
        return {"available": False, "runtime": rt,
                "detail": (err or out).strip()[:300],
                "containers": []}
    return {"available": True, "runtime": rt,
            "containers": normalize_container_stats(
                parse_stats_json(out))}


def overview(runner=None):
    result = {
        "host": host_snapshot(),
        "vms": vm_stats(runner=runner),
        "containers": container_stats(runner=runner),
    }
    audit.record("monitor.overview", "host",
                 vm_available=result["vms"][
                     "available"],
                 ct_available=result["containers"][
                     "available"])
    return result
