"""Wi-Fi management (§3) over NetworkManager.

Passwords are never stored by Dayo and never displayed:
saved-network secrets live in NM's storage (keyring /
root-owned settings). Connecting to a *saved* network
passes no password at all. New-network connects warn
about argv visibility (see nmcli.connect_new) and are
confirmation-gated, as are forget/disconnect/radio-off.
"""

from . import audit, nmcli as _nm, proc as _proc, sysinfo


class WifiError(Exception):
    pass


def status(runner=None):
    adapters = [i for i in sysinfo.interfaces(runner=runner)
                if i["kind"] == "wireless"]
    result = {
        "adapters": adapters,
        "radio": None, "detail": None,
        "airplane_mode": None,
    }
    if _nm.available(runner):
        try:
            result["radio"] = _nm.radio_wifi(
                runner=runner)["radio"]
        except _nm.NmError as exc:
            result["detail"] = str(exc)
    if _proc.which("rfkill") or runner is not None:
        try:
            rc, out, _err = _proc.run(
                ["rfkill", "list", "wifi"], timeout=10,
                runner=runner)
            if rc == 0:
                result["rfkill"] = out.strip()[-500:]
                result["airplane_mode"] = (
                    "all soft-blocked" in out.lower()
                    or "soft blocked: yes" in out.lower())
        except _proc.ProcError:
            pass
    if not adapters and not result["radio"]:
        result["detail"] = (
            "no wireless adapter detected via /sys "
            "(and no NM radio state) on this system")
    return result


def scan(device=None, runner=None):
    result = _nm.wifi_scan(device=device, runner=runner)
    result["adapters"] = [i["name"] for i in
                          sysinfo.interfaces(runner=runner)
                          if i["kind"] == "wireless"]
    return result


def saved_networks(runner=None):
    data = _nm.connections(runner=runner)
    saved = [c for c in data["connections"]
             if "wireless" in (c["type"] or "")
             or "wifi" in (c["type"] or "")]
    return {"available": data["available"],
            "saved": saved,
            "detail": None if data["available"] else
            "NetworkManager not present; no saved "
            "networks visible"}


def connect_saved(name, confirm=False, runner=None):
    if not confirm:
        raise WifiError(
            "connecting requires explicit confirmation")
    result = _nm.connect_saved(name, runner=runner)
    audit.history("wifi.connect_saved", name)
    audit.record("wifi.connect_saved", name)
    return result


def connect_new(ssid, password=None, hidden=False,
                confirm=False, runner=None):
    if not confirm:
        raise WifiError(
            "connecting to a new network requires "
            "explicit confirmation (current connection "
            "may drop)")
    if not ssid or len(ssid) > 32:
        raise WifiError("SSID must be 1-32 characters")
    if password is not None and not (8 <= len(password) <= 63):
        raise WifiError(
            "WPA password must be 8-63 characters "
            "(leave empty for open networks)")
    result = _nm.connect_new(ssid, password=password,
                             hidden=hidden, runner=runner)
    audit.history("wifi.connect_new", ssid,
                  hidden=bool(hidden))
    audit.record("wifi.connect_new", ssid)
    warning = None
    if password:
        warning = ("password was passed to nmcli argv "
                   "(briefly visible to same-host process "
                   "listings) and is stored by "
                   "NetworkManager, never by Dayo; "
                   "plasma-nm's dialog avoids argv")
    return {**result, "warning": warning}


def disconnect(device, confirm=False, runner=None):
    if not confirm:
        raise WifiError(
            "disconnecting requires explicit confirmation")
    result = _nm.disconnect_device(device, runner=runner)
    audit.history("wifi.disconnect", device)
    return result


def forget(name, confirm=False, runner=None):
    if not confirm:
        raise WifiError(
            "forgetting a saved network requires "
            "explicit confirmation")
    result = _nm.delete_connection(name, runner=runner)
    audit.history("wifi.forget", name)
    audit.record("wifi.forget", name)
    return result


def set_radio(on, confirm=False, runner=None):
    if not confirm:
        raise WifiError(
            "changing the Wi-Fi radio (airplane mode) "
            "requires explicit confirmation")
    result = _nm.set_radio_wifi(on, runner=runner)
    audit.history("wifi.radio", "on" if on else "off")
    return result
