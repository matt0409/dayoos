"""Gaming network diagnostics for Dayo OS (Phase 18).

Read-only by design: interface state via the Phase 9 Device
Manager, latency/packet-loss via `ping` (parsed, never
invented), DNS servers from the real resolver config, and
firewall status from the Phase 14 Security Center. Nothing
here changes network settings, DNS, or the firewall — gaming
guidance is advisory only.
"""

import re
import shutil
import subprocess
from pathlib import Path

_PING_LOSS_RE = re.compile(r"(\d+(?:\.\d+)?)% packet loss")
_PING_AVG_RE = re.compile(
    r"(?:rtt|round-trip) min/avg/max/(?:mdev|stddev) = "
    r"([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)\s?ms")


def _devices():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_devices import engine as dev  # noqa: PLC0415
    return dev


def parse_ping_output(text):
    """Extract loss% and avg RTT from ping output (real parse)."""
    loss_match = _PING_LOSS_RE.search(text or "")
    avg_match = _PING_AVG_RE.search(text or "")
    return {
        "packet_loss_percent": float(loss_match.group(1))
        if loss_match else None,
        "avg_ms": float(avg_match.group(2)) if avg_match else None,
        "min_ms": float(avg_match.group(1)) if avg_match else None,
        "max_ms": float(avg_match.group(3)) if avg_match else None,
    }


def latency(target="1.1.1.1", count=4, runner=None):
    """Ping-based latency/loss measurement (or honest absence)."""
    binary = shutil.which("ping")
    if not binary:
        return {"available": False, "target": target,
                "detail": "ping not installed (package: iputils-ping)"}
    run = runner or subprocess.run
    argv = [binary, "-c", str(count), "-W", "2", target]
    try:
        proc = run(argv, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "target": target,
                "detail": f"ping failed: {exc}"}
    combined = (proc.stdout or "") + (proc.stderr or "")
    parsed = parse_ping_output(combined)
    if parsed["avg_ms"] is None and proc.returncode != 0:
        return {"available": True, "target": target,
                "reachable": False,
                "detail": "no replies from target "
                          + combined.strip().splitlines()[-1][:160]
                          if combined.strip() else
                          "no replies from target"}
    return {"available": True, "target": target, "reachable": True,
            **parsed,
            "detail": (f"avg {parsed['avg_ms']} ms, loss "
                       f"{parsed['packet_loss_percent']}%"
                       if parsed["avg_ms"] is not None else
                       "target answered but timings unparsed")}


def dns_servers(resolv_path="/etc/resolv.conf"):
    servers = []
    try:
        for line in Path(resolv_path).read_text(
                errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "nameserver":
                servers.append(parts[1])
    except OSError:
        pass
    return servers


def firewall_summary():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    try:
        from dayo_security import engine as sec  # noqa: PLC0415
        status = sec.firewall_status()
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Security Center unavailable: {exc}"}
    keep = {k: status.get(k) for k in
            ("state", "detail", "inbound_policy",
             "outbound_policy", "rule_count")
            if k in status}
    keep.setdefault("state", None)
    keep["available"] = True
    keep["note"] = ("Read-only status from Dayo Security Center. "
                    "Gaming never disables the firewall; open "
                    "ports only for specific games you trust, "
                    "in the Security Center.")
    return keep


def interfaces():
    try:
        rows = _devices().network_interfaces()
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "interfaces": [],
                "detail": f"Device Manager unavailable: {exc}"}
    out = []
    for iface in rows:
        out.append({
            "name": iface.get("name", "?"),
            "kind": iface.get("kind") or iface.get("type") or "unknown",
            "state": iface.get("operstate") or iface.get("state")
            or "unknown",
            "driver": iface.get("driver", ""),
            "speed_mbps": iface.get("speed_mbps"),
        })
    return {"available": True, "interfaces": out}


def diagnose(target="1.1.1.1", runner=None, resolv_path="/etc/resolv.conf"):
    servers = dns_servers(resolv_path)
    result = {
        "interfaces": interfaces(),
        "latency": latency(target, runner=runner),
        "dns": {"servers": servers,
                "guidance": ("DNS is shown for information only. "
                             "Dayo Gaming does not change DNS; "
                             "use Settings → Connections if you "
                             "want a specific resolver."),
                "detail": (f"{len(servers)} resolver(s) configured"
                           if servers else
                           "no nameserver lines found in "
                           "/etc/resolv.conf (may be systemd-"
                           "resolved stub)")},
        "firewall": firewall_summary(),
    }
    notes = []
    lat = result["latency"]
    if lat.get("packet_loss_percent") not in (None, 0):
        notes.append(
            f"Packet loss {lat['packet_loss_percent']}% detected "
            f"— check Wi-Fi signal/router placement; wired "
            f"Ethernet eliminates most loss.")
    if lat.get("avg_ms") is not None and lat["avg_ms"] > 80:
        notes.append(
            f"Average latency {lat['avg_ms']} ms is high for "
            f"real-time games; prefer wired Ethernet or a "
            f"closer server.")
    wired = [i for i in result["interfaces"].get("interfaces", [])
             if i["kind"] == "wired"]
    if not wired:
        notes.append("No wired Ethernet detected; Wi-Fi adds "
                     "jitter — Ethernet is recommended for "
                     "competitive play.")
    result["notes"] = notes
    return result
