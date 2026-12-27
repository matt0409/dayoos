"""Live interface/route inventory (Phase 25, §5).

Sources, in trust order: /sys/class/net (kind, driver,
MAC, MTU, operstate, speed), /proc/net/dev (counters),
and `ip -j` (addresses, routes) when iproute2 is present.
Nothing is invented: a field is None when the kernel does
not expose it (e.g. speed on loopback/virtual links).
Works with no NetworkManager (containers, live env).
"""

import json
from pathlib import Path

from . import proc as _proc

SYS_NET = Path("/sys/class/net")
PROC_DEV = Path("/proc/net/dev")
PROC_ROUTE = Path("/proc/net/route")


def _read(path):
    try:
        return Path(path).read_text(errors="ignore").strip() \
            or None
    except OSError:
        return None


def counters(proc_dev=None):
    """{iface: {rx_bytes, tx_bytes, rx_packets, tx_packets,
    rx_errors, tx_errors, rx_dropped, tx_dropped}}"""
    path = Path(proc_dev) if proc_dev else PROC_DEV
    out = {}
    try:
        lines = path.read_text(errors="ignore").splitlines()
    except OSError:
        return out
    for line in lines[2:]:
        if ":" not in line:
            continue
        name, rest = line.split(":", 1)
        fields = rest.split()
        if len(fields) < 16:
            continue
        try:
            nums = [int(f) for f in fields]
        except ValueError:
            continue
        out[name.strip()] = {
            "rx_bytes": nums[0], "rx_packets": nums[1],
            "rx_errors": nums[2], "rx_dropped": nums[3],
            "tx_bytes": nums[8], "tx_packets": nums[9],
            "tx_errors": nums[10], "tx_dropped": nums[11],
        }
    return out


def _ip_json(args, runner=None):
    tool = _proc.which("ip")
    if not tool and runner is None:
        return None
    try:
        rc, out, _err = _proc.run(
            [tool or "ip", "-j", *args], timeout=10,
            runner=runner)
    except _proc.ProcError:
        return None
    if rc != 0:
        return None
    try:
        return json.loads(out)
    except ValueError:
        return None


def _kind(entry_dir):
    p = Path(entry_dir)
    if (p / "phy80211").exists() or (p / "wireless").exists():
        return "wireless"
    if (p / "bridge").is_dir():
        return "bridge"
    if (p / "bonding").exists():
        return "bond"
    link = _read(p / "type")
    # /sys reports ARPHRD_LOOPBACK numerically (772).
    if link in ("loopback", "772") or p.name == "lo":
        return "loopback"
    return "ethernet"


def interfaces(sys_net=None, proc_dev=None, runner=None):
    root = Path(sys_net) if sys_net else SYS_NET
    stats = counters(proc_dev)
    ip_data = _ip_json(["addr"], runner=runner) or []
    by_name = {}
    if isinstance(ip_data, list):
        for item in ip_data:
            if isinstance(item, dict) and item.get("ifname"):
                by_name[item["ifname"]] = item
    out = []
    if not root.is_dir():
        return out
    for entry in sorted(root.iterdir()):
        name = entry.name
        driver = None
        link = entry / "device" / "driver"
        try:
            if link.is_symlink():
                driver = link.resolve().name
        except OSError:
            driver = None
        speed_raw = _read(entry / "speed")
        try:
            speed = int(speed_raw) if speed_raw else None
            if speed is not None and speed <= 0:
                speed = None
        except ValueError:
            speed = None
        extra = by_name.get(name, {})
        addrs = []
        for info in extra.get("addr_info") or []:
            addrs.append({
                "family": info.get("family"),
                "address": info.get("local"),
                "prefixlen": info.get("prefixlen"),
                "scope": info.get("scope"),
            })
        out.append({
            "name": name,
            "kind": _kind(entry),
            "mac": _read(entry / "address"),
            "mtu": int(_read(entry / "mtu") or 0) or None,
            "operstate": _read(entry / "operstate"),
            "carrier": _read(entry / "carrier"),
            "driver": driver,
            "speed_mbps": speed,
            "addresses": addrs,
            "counters": stats.get(name),
        })
    return out


def routes(proc_route=None, runner=None):
    ip_data = _ip_json(["route"], runner=runner)
    if isinstance(ip_data, list):
        out = []
        for item in ip_data:
            if not isinstance(item, dict):
                continue
            out.append({
                "destination": item.get("dst"),
                "gateway": item.get("gateway"),
                "device": item.get("dev"),
                "protocol": item.get("protocol"),
                "is_default": item.get("dst") == "default",
            })
        return out
    # Fallback: /proc/net/route (hex, little-endian IPv4).
    path = Path(proc_route) if proc_route else PROC_ROUTE
    out = []
    try:
        lines = path.read_text(errors="ignore").splitlines()
    except OSError:
        return out
    for line in lines[1:]:
        fields = line.split()
        if len(fields) < 8:
            continue
        try:
            dest = _hex_ip(fields[1])
            gw = _hex_ip(fields[2])
            mask = _hex_ip(fields[7])
        except (ValueError, IndexError):
            continue
        is_default = dest == "0.0.0.0"
        out.append({
            "destination": ("default" if is_default else
                            f"{dest}/{_mask_len(mask)}"),
            "gateway": gw if gw != "0.0.0.0" else None,
            "device": fields[0],
            "protocol": "kernel/proc",
            "is_default": is_default,
        })
    return out


def _hex_ip(hexvalue):
    value = int(hexvalue, 16)
    return ".".join(str((value >> (8 * i)) & 0xFF)
                    for i in range(4))


def _mask_len(mask):
    return sum(bin(int(part)).count("1")
               for part in mask.split("."))


def default_gateway(route_list=None):
    for route in (route_list if route_list is not None
                  else routes()):
        if route.get("is_default"):
            return route
    return None


def listeners(runner=None):
    """Listening TCP/UDP sockets via `ss` (may be empty)."""
    tool = _proc.which("ss")
    if not tool and runner is None:
        return {"available": False, "detail":
                "ss (iproute2) not present"}
    try:
        rc, out, _err = _proc.run(
            [tool or "ss", "-tlnp"], timeout=10,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "detail": str(exc)}
    rows = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 5:
            rows.append({"state": parts[0],
                         "local": parts[4],
                         "process": " ".join(parts[5:]) or None})
    return {"available": rc == 0, "listeners": rows,
            "detail": None if rc == 0 else
            "ss failed (privileges/output)"}
