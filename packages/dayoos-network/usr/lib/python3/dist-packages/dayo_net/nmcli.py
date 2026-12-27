"""NetworkManager adapter via structured `nmcli` argv.

NetworkManager is Dayo ISO's connection manager
(`network-manager` + `plasma-nm`, Calamares backend
`network-manager`). All control goes through `nmcli`
list-argv calls — no shell, no D-Bus hand-rolling, no
second manager. When nmcli is absent every function
returns an honest unavailable result; parsers are pure
and fake-runner tested.
"""

from . import proc as _proc


class NmError(Exception):
    pass


def available(runner=None):
    if runner is not None:
        return True
    return _proc.which("nmcli") is not None


def _run(args, runner=None, timeout=30):
    rc, out, err = _proc.run(["nmcli", *args],
                             timeout=timeout, runner=runner)
    if rc != 0:
        raise NmError(
            f"nmcli {' '.join(args[:2])} failed: "
            f"{(err or out).strip()[:300]}")
    return out


def split_terse(line):
    """Split nmcli -t output (':' sep, '\\:'/'\\\\' escapes)."""
    fields, cur, i = [], [], 0
    text = line.rstrip("\n")
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            cur.append(text[i + 1])
            i += 2
        elif ch == ":":
            fields.append("".join(cur))
            cur = []
            i += 1
        else:
            cur.append(ch)
            i += 1
    fields.append("".join(cur))
    return fields


def parse_devices(text):
    devices = []
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        parts = split_terse(line)
        if len(parts) < 4:
            continue
        devices.append({
            "device": parts[0], "type": parts[1],
            "state": parts[2],
            "connection": ":".join(parts[3:]) or None,
        })
    return devices


def parse_connections(text):
    conns = []
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        parts = split_terse(line)
        if len(parts) < 3:
            continue
        conns.append({
            "name": parts[0],
            "uuid": parts[1] if len(parts) > 1 else None,
            "type": ":".join(parts[2:3]) or None,
            "device": parts[3] if len(parts) > 3 else None,
        })
    return conns


def devices(runner=None):
    if not available(runner):
        return {"available": False, "detail":
                "NetworkManager (nmcli) not present on "
                "this system; showing kernel data only",
                "devices": []}
    out = _run(["-t", "-f", "DEVICE,TYPE,STATE,CONNECTION",
                "device", "status"], runner=runner)
    return {"available": True, "via": "nmcli",
            "devices": parse_devices(out)}


def connections(runner=None):
    if not available(runner):
        return {"available": False, "connections": []}
    out = _run(["-t", "-f", "NAME,UUID,TYPE,DEVICE",
                "connection", "show"], runner=runner)
    return {"available": True,
            "connections": parse_connections(out)}


def device_detail(device, runner=None):
    """`nmcli device show` parsed to a flat dict."""
    out = _run(["device", "show", device], runner=runner)
    result = {}
    for line in out.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip()
    return result


def radio_wifi(runner=None):
    if not available(runner):
        return {"available": False, "radio": None}
    out = _run(["radio", "wifi"], runner=runner,
               timeout=10)
    return {"available": True,
            "radio": out.strip().lower() or None}


def set_radio_wifi(on, runner=None):
    out = _run(["radio", "wifi", "on" if on else "off"],
               runner=runner)
    return {"radio": "on" if on else "off",
            "output": out.strip()[:200]}


def parse_wifi_list(text):
    networks = []
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        parts = split_terse(line)
        if len(parts) >= 5:
            ssid, bssid, signal, bars, security = parts[:5]
            try:
                sig = int(signal)
            except ValueError:
                sig = None
            networks.append({
                "ssid": ssid, "bssid": bssid,
                "signal_percent": sig, "bars": bars,
                "security": security or None,
                "hidden": ssid == "" or ssid == "--",
            })
    return networks


def wifi_scan(device=None, runner=None):
    if not available(runner):
        return {"available": False, "networks": [],
                "detail": "NetworkManager (nmcli) not "
                          "present; cannot scan"}
    args = ["-t", "-f", "SSID,BSSID,SIGNAL,BARS,SECURITY",
            "device", "wifi", "list"]
    if device:
        args += ["ifname", device]
    out = _run(args, runner=runner, timeout=60)
    return {"available": True,
            "networks": parse_wifi_list(out)}


def connect_saved(name, runner=None):
    """Activate an existing NM connection (secret already
    in NM keyring) — no password touches argv."""
    out = _run(["connection", "up", "id", name],
               runner=runner, timeout=60)
    return {"connected": True, "name": name,
            "output": out.strip()[:200]}


def connect_new(ssid, password=None, hidden=False,
                runner=None):
    """Create+activate a Wi-Fi connection.

    WARNING: the password travels in nmcli's argv and is
    briefly visible to same-host process listings; the
    durable secret is stored by NetworkManager. Prefer
    plasma-nm's dialog for secret entry. The password is
    never echoed into results/audit by Dayo code.
    """
    args = ["device", "wifi", "connect", ssid]
    if password:
        args += ["password", password]
    if hidden:
        args += ["--hidden", "yes"]
    out = _run(args, runner=runner, timeout=90)
    return {"connected": True, "ssid": ssid,
            "hidden": bool(hidden),
            "output": out.strip()[:200]}


def disconnect_device(device, runner=None):
    out = _run(["device", "disconnect", device],
               runner=runner, timeout=60)
    return {"disconnected": True, "device": device,
            "output": out.strip()[:200]}


def delete_connection(name, runner=None):
    out = _run(["connection", "delete", "id", name],
               runner=runner, timeout=30)
    return {"deleted": True, "name": name,
            "output": out.strip()[:200]}


def modify_connection(name, settings, runner=None,
                      timeout=60):
    """settings: list of (key, value) nmcli settings."""
    args = ["connection", "modify", "id", name]
    for key, value in settings:
        args += [key, value]
    out = _run(args, runner=runner, timeout=timeout)
    return {"modified": True, "name": name,
            "keys": [k for k, _v in settings],
            "output": out.strip()[:200]}


def show_connection(name, runner=None):
    out = _run(["connection", "show", "id", name],
               runner=runner)
    result = {}
    for line in out.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip()
    return result
