"""Wi-Fi hotspot / connection sharing (§14).

Capability is proven, not assumed: NM present + a
wireless adapter + (iw phy info showing AP mode when iw
exists). Without proof Dayo reports unknown/unsupported
and refuses to claim hotspot works. Passwords follow
the Wi-Fi rules (never stored/logged by Dayo; WPA2
8-63 chars enforced; open hotspot warns loudly).
"""

import re

from . import audit, nmcli as _nm, proc as _proc, sysinfo


class HotspotError(Exception):
    pass


def capability(runner=None):
    adapters = [i for i in sysinfo.interfaces(runner=runner)
                if i["kind"] == "wireless"]
    nm = _nm.available(runner) if runner is None else None
    ap_mode = None
    iw = _proc.which("iw")
    if iw or runner is not None:
        for adapter in adapters:
            try:
                rc, out, _err = _proc.run(
                    [iw or "iw", "phy",
                     f"phy#{adapter['name']}", "info"]
                    if iw else
                    ["iw", "phy", "info"],
                    timeout=15, runner=runner)
            except _proc.ProcError:
                continue
            if rc == 0:
                ap_mode = bool(re.search(
                    r"Supported interface modes:.*\bAP\b",
                    out, re.DOTALL))
                break
    if not adapters:
        verdict = False
        detail = "no wireless adapter detected"
    elif nm is False:
        verdict = False
        detail = ("NetworkManager not present; hotspot "
                  "via NM unavailable")
    elif ap_mode is True:
        verdict = True
        detail = "adapter + iw confirm AP mode support"
    elif ap_mode is False:
        verdict = False
        detail = "iw reports no AP interface mode"
    else:
        verdict = None
        detail = ("AP-mode capability unproven (no iw "
                  "output); hotspot start will be "
                  "attempted only with explicit "
                  "confirmation and may fail honestly")
    return {"supported": verdict, "adapters": adapters,
            "nmcli": nm, "ap_mode_confirmed": ap_mode,
            "detail": detail}


def start(ssid, password=None, device=None,
          confirm=False, runner=None):
    if not confirm:
        raise HotspotError(
            "starting a hotspot requires explicit "
            "confirmation")
    if not ssid or len(ssid) > 32:
        raise HotspotError("SSID must be 1-32 characters")
    if password is not None and \
            not (8 <= len(password) <= 63):
        raise HotspotError(
            "hotspot password must be 8-63 characters "
            "(WPA2) or omitted for an open hotspot")
    args = ["device", "wifi", "hotspot"]
    if device:
        args += ["ifname", device]
    args += ["ssid", ssid]
    if password:
        args += ["password", password]
    rc, out, err = _proc.run(["nmcli", *args],
                             timeout=90, runner=runner)
    if rc != 0:
        raise HotspotError(
            f"hotspot start failed: "
            f"{(err or out).strip()[:300]}")
    audit.history("hotspot.start", ssid)
    audit.record("hotspot.start", ssid)
    warning = None
    if not password:
        warning = ("OPEN hotspot: anyone in range can "
                   "join and use your connection")
    return {"started": True, "ssid": ssid,
            "encrypted": bool(password),
            "output": out.strip()[:200],
            "warning": warning,
            "detail": "password stored by "
                      "NetworkManager only; never "
                      "logged by Dayo"}


def stop(name="Hotspot", confirm=False, runner=None):
    if not confirm:
        raise HotspotError(
            "stopping a hotspot requires explicit "
            "confirmation")
    _nm._run(["connection", "down", "id", name],
             runner=runner, timeout=60)
    audit.history("hotspot.stop", name)
    return {"stopped": True, "name": name}


def neighbors(runner=None):
    """Observed ARP/NDP neighbours — indicative only,
    NOT an authoritative hotspot client list."""
    tool = _proc.which("ip")
    if not tool and runner is None:
        return {"available": False, "detail":
                "iproute2 not present"}
    try:
        rc, out, _err = _proc.run(
            [tool or "ip", "neigh"], timeout=10,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "detail": str(exc)}
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3:
            rows.append({"address": parts[0],
                         "state": parts[-1],
                         "raw": " ".join(parts[1:])[:120]})
    return {"available": rc == 0, "neighbors": rows,
            "detail": "observed neighbour table; "
                      "authoritative client/lease list "
                      "depends on NM/DHCP server state"}
