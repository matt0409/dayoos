"""VPN management (§6) — detection + NM profiles.

Dayo ISO bundles no VPN provider and claims no
anonymity. Support is whatever the target system has:
NetworkManager VPN plugins, `wg` (WireGuard tools),
`openvpn`, or strongSwan binaries. Profiles are listed
and toggled through NM; imports go through
`nmcli connection import` on a user-chosen file.
A reliable kill switch is NOT claimed: see
`kill_switch_status`.
"""

from pathlib import Path

from . import audit, nmcli as _nm, proc as _proc

VPN_TYPES = ("wireguard", "openvpn", "vpn", "ipsec")


class VpnError(Exception):
    pass


def tech_status(runner=None):
    def _present(tool):
        if runner is not None:
            return None  # unknown under fake runner
        return _proc.which(tool) is not None
    result = {
        "wireguard_tools": _present("wg"),
        "openvpn": _present("openvpn"),
        "strongswan": _present("strongswan")
        or _present("ipsec"),
        "nmcli": _nm.available(runner)
        if runner is None else None,
        "detail": "install plugins/tools via App Center "
                  "(network-manager-wireguard/-openvpn, "
                  "wireguard-tools, openvpn, strongswan); "
                  "Dayo bundles none of them",
    }
    if _nm.available(runner) or runner is not None:
        try:
            arrived = _nm.connections(runner=runner)
            types = sorted({(c["type"] or "")
                            for c in arrived["connections"]})
            result["connection_types_seen"] = types
            result["nm_plugins_seen"] = [
                t for t in types if t in VPN_TYPES]
        except _nm.NmError as exc:
            result["detail"] = str(exc)
    return result


def profiles(runner=None):
    data = _nm.connections(runner=runner)
    vpn = [c for c in data["connections"]
           if any(t in (c["type"] or "")
                  for t in VPN_TYPES)]
    return {"available": data["available"],
            "profiles": vpn,
            "detail": None if data["available"] else
            "NetworkManager not present; no VPN profiles "
            "visible"}


def connect(name, confirm=False, runner=None):
    if not confirm:
        raise VpnError(
            "connecting a VPN requires explicit "
            "confirmation (routing/DNS will change)")
    result = _nm.connect_saved(name, runner=runner)
    audit.history("vpn.connect", name)
    return {**result, "leak_warning":
            "DNS/routing follow the VPN profile's "
            "settings; verify with DNS status + a leak "
            "check after connecting"}


def disconnect(name, confirm=False, runner=None):
    if not confirm:
        raise VpnError(
            "disconnecting a VPN requires explicit "
            "confirmation")
    _nm._run(["connection", "down", "id", name],
             runner=runner, timeout=60)
    audit.history("vpn.disconnect", name)
    return {"disconnected": True, "name": name}


def import_profile(path, confirm=False, runner=None):
    """Import a user-chosen .conf/.ovpn via nmcli.

    The file is imported by NetworkManager; Dayo does not
    parse or execute its contents."""
    if not confirm:
        raise VpnError(
            "importing a VPN profile requires explicit "
            "confirmation")
    candidate = Path(path)
    if not candidate.is_file():
        raise VpnError(f"profile file not found: {path}")
    if candidate.suffix.lower() not in (".conf", ".ovpn"):
        raise VpnError(
            "supported imports: WireGuard .conf or "
            "OpenVPN .ovpn files")
    out = _nm._run(
        ["connection", "import", "type",
         "wireguard" if candidate.suffix.lower() == ".conf"
         else "openvpn", "file", str(candidate)],
        runner=runner, timeout=60)
    audit.history("vpn.import", candidate.name)
    return {"imported": True, "file": candidate.name,
            "output": out.strip()[:300],
            "detail": "profile stored by NetworkManager; "
                      "review its DNS/routing settings "
                      "before connecting"}


def kill_switch_status(runner=None):
    """NM has no reliable built-in kill switch; a real
    one needs firewall rules (Security Center) that can
    lock the user out. Phase 25 therefore reports the
    status honestly instead of pretending."""
    return {
        "supported": False,
        "classification": "NOT IMPLEMENTED (reliable)",
        "detail": "NetworkManager has no native kill "
                  "switch. A firewall-based switch "
                  "(block non-VPN egress) is possible "
                  "via Security Center custom rules but "
                  "can strand connectivity if misapplied; "
                  "Dayo will not enable it automatically. "
                  "Use your VPN provider's kill switch "
                  "where offered, and verify DNS after "
                  "connecting.",
    }
