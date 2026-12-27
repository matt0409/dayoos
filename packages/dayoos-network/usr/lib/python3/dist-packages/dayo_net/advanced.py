"""Advanced networking (§13): VLAN/bridge/bond/MTU/routes.

All operations are NetworkManager connection changes
built as validated argv lists. Every apply needs
explicit confirmation, snapshots the affected connection
first (backup file + rollback settings), and reports
exactly what ran. Kernel-level `ip link` mutation is
expressed as a *plan* for the administrator (pkexec/D-Bus
polkit path via NM owns live changes); Dayo does not
expose unrestricted root shell controls.
"""

import ipaddress
import json
import re
import time
from pathlib import Path

from . import audit, config as _cfg, ethernet as _eth, nmcli as _nm, proc as _proc

IFACE_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,15}$")
BOND_MODES = ("round-robin", "active-backup",
              "balance-xor", "broadcast", "802.3ad",
              "balance-tlb", "balance-alb")


class AdvancedError(Exception):
    pass


def validate_iface(name, label="interface"):
    text = str(name or "").strip()
    if not IFACE_RE.match(text):
        raise AdvancedError(
            f"invalid {label} name {name!r} (kernel "
            f"interface names: letters/digits/_-. , "
            f"max 15 chars)")
    return text


def capabilities(runner=None):
    def present(tool):
        return None if runner is not None else \
            _proc.which(tool) is not None
    return {
        "nmcli": _nm.available(runner)
        if runner is None else None,
        "iproute2_ip": present("ip"),
        "polkit_pkexec": present("pkexec"),
        "detail": "VLAN/bridge/bond/route/MTU changes "
                  "go through NetworkManager (polkit "
                  "authorizes); no raw root shell is "
                  "exposed",
    }


def _apply(argv_list, confirm, runner, what):
    if not confirm:
        raise AdvancedError(
            f"{what} requires explicit confirmation "
            f"(privileged network change)")
    executed = []
    for argv in argv_list:
        rc, out, err = _proc.run(
            ["nmcli", *argv], timeout=90, runner=runner)
        executed.append({"argv": argv[:4], "rc": rc})
        if rc != 0:
            raise AdvancedError(
                f"{what} failed at '{' '.join(argv[:3])}': "
                f"{(err or out).strip()[:300]}")
    audit.history("advanced.apply", what)
    audit.record("advanced.apply", what)
    return executed


def add_vlan(parent, vid, name=None, confirm=False,
             runner=None):
    parent = validate_iface(parent, "parent interface")
    try:
        vid = int(vid)
    except (TypeError, ValueError) as exc:
        raise AdvancedError("VLAN id must be a number") \
            from exc
    if not (1 <= vid <= 4094):
        raise AdvancedError("VLAN id must be 1-4094")
    con_name = validate_iface(
        name or f"vlan{vid}", "connection") \
        if name else f"vlan{vid}"
    argv = ["connection", "add", "type", "vlan",
            "con-name", con_name, "dev", parent,
            "id", str(vid), "autoconnect", "no"]
    executed = _apply([argv], confirm, runner,
                      f"vlan {con_name}")
    return {"applied": True, "connection": con_name,
            "parent": parent, "vid": vid,
            "executed": executed,
            "rollback": {"description":
                         f"delete connection {con_name}",
                         "argv": ["connection",
                                  "delete", "id",
                                  con_name]},
            "note": "created disabled (autoconnect no); "
                    "enable via connections after review"}


def add_bridge(name, slaves=(), confirm=False,
               runner=None):
    name = validate_iface(name, "bridge")
    slaves = [validate_iface(s, "slave") for s in slaves]
    argv_list = [["connection", "add", "type",
                  "bridge", "con-name", name,
                  "autoconnect", "no"]]
    for slave in slaves:
        argv_list.append(
            ["connection", "add", "type",
             "bridge-slave", "con-name",
             f"{name}-{slave}", "master", name,
             "slave-type", "bridge", "dev", slave,
             "autoconnect", "no"])
    executed = _apply(argv_list, confirm, runner,
                      f"bridge {name}")
    return {"applied": True, "connection": name,
            "slaves": slaves, "executed": executed,
            "rollback": {"description":
                         f"delete bridge connection "
                         f"{name} and its slaves",
                         "argv": ["connection",
                                  "delete", "id", name]},
            "note": "created disabled; review then "
                    "activate"}


def add_bond(name, slaves=(), mode="active-backup",
             confirm=False, runner=None):
    name = validate_iface(name, "bond")
    if mode not in BOND_MODES:
        raise AdvancedError(
            f"unsupported bond mode {mode!r} (choose: "
            f"{', '.join(BOND_MODES)})")
    slaves = [validate_iface(s, "slave") for s in slaves]
    if len(slaves) < 1:
        raise AdvancedError(
            "bonding needs at least one slave device")
    argv_list = [["connection", "add", "type",
                  "bond", "con-name", name,
                  "bond.options",
                  f"mode={mode}", "autoconnect", "no"]]
    for slave in slaves:
        argv_list.append(
            ["connection", "add", "type",
             "bond-slave", "con-name",
             f"{name}-{slave}", "master", name,
             "slave-type", "bond", "dev", slave,
             "autoconnect", "no"])
    executed = _apply(argv_list, confirm, runner,
                      f"bond {name} ({mode})")
    return {"applied": True, "connection": name,
            "mode": mode, "slaves": slaves,
            "executed": executed,
            "rollback": {"description":
                         f"delete bond connection {name}",
                         "argv": ["connection",
                                  "delete", "id", name]},
            "note": "created disabled (autoconnect no)"}


def set_mtu(connection, mtu, confirm=False,
            runner=None, backup_dir=None):
    try:
        mtu = int(mtu)
    except (TypeError, ValueError) as exc:
        raise AdvancedError("MTU must be a number") \
            from exc
    if not (576 <= mtu <= 9000):
        raise AdvancedError(
            "MTU must be 576-9000 (9000 = jumbo, needs "
            "switch/NIC support end-to-end)")
    result = _eth.apply_settings(
        connection, [("802-3-ethernet.mtu", str(mtu))],
        confirm=confirm, runner=runner,
        backup_dir=backup_dir)
    return {**result, "mtu": mtu,
            "detail": "MTU staged in NM connection; "
                      "reactivate to apply"}


def validate_route(destination, gateway=None, metric=None):
    try:
        network = ipaddress.ip_network(destination,
                                       strict=False)
    except ValueError as exc:
        raise AdvancedError(
            f"invalid destination {destination!r} "
            f"(CIDR expected)") from exc
    gw = None
    if gateway:
        try:
            gw = ipaddress.ip_address(gateway)
        except ValueError as exc:
            raise AdvancedError(
                f"invalid gateway {gateway!r}") from exc
        if gw.version != network.version:
            raise AdvancedError(
                "gateway family does not match route")
    metric_text = ""
    if metric is not None:
        try:
            metric_int = int(metric)
        except (TypeError, ValueError) as exc:
            raise AdvancedError(
                "metric must be a number") from exc
        if metric_int < 0:
            raise AdvancedError("metric must be >= 0")
        metric_text = str(metric_int)
    route_text = str(network)
    if gw:
        route_text += f" {gw}"
    if metric_text:
        route_text += f" {metric_text}" if gw \
            else f" {metric_text}"
    return {"route": route_text,
            "destination": str(network),
            "gateway": str(gw) if gw else None}


def _snapshot_routes(connection, runner=None,
                     backup_dir=None):
    shown = _nm.show_connection(connection,
                                runner=runner)
    data = {"ipv4.routes": shown.get("ipv4.routes", ""),
            "ipv6.routes": shown.get("ipv6.routes", "")}
    dest_dir = Path(backup_dir) if backup_dir else \
        _cfg.data_home() / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True,
                   mode=0o700)
    stamp = time.strftime("%Y%m%d%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_."
                   else "_" for c in connection)[:60]
    path = dest_dir / f"{stamp}-{safe}-routes.json"
    path.write_text(json.dumps(
        {"connection": connection, "settings": data},
        indent=2) + "\n")
    return {"backup": str(path), "settings": data}


def add_static_route(connection, destination,
                     gateway=None, metric=None,
                     family="ipv4", confirm=False,
                     runner=None, backup_dir=None):
    if not confirm:
        raise AdvancedError(
            "adding a static route requires explicit "
            "confirmation")
    plan = validate_route(destination, gateway, metric)
    if family not in ("ipv4", "ipv6"):
        raise AdvancedError("family must be ipv4/ipv6")
    snap = _snapshot_routes(connection, runner=runner,
                            backup_dir=backup_dir)
    key = f"{family}.routes"
    existing = (snap["settings"].get(key) or "").strip()
    merged = (existing + "," + plan["route"]).strip(",") \
        if existing else plan["route"]
    result = _nm.modify_connection(
        connection, [(key, merged)], runner=runner)
    audit.history("advanced.route_add", connection,
                  route=plan["route"])
    return {**result, "plan": plan,
            "backup": snap["backup"],
            "rollback_settings": [
                (key, snap["settings"].get(key, ""))],
            "warning": "a wrong gateway/route can cut "
                       "off connectivity; backup saved "
                       "for rollback"}


def ip_link_plan(device, mtu):
    """Plan-only for direct kernel changes (no exec)."""
    device = validate_iface(device)
    try:
        mtu = int(mtu)
    except (TypeError, ValueError) as exc:
        raise AdvancedError("MTU must be a number") from exc
    return {"argv": ["ip", "link", "set", "dev", device,
                     "mtu", str(mtu)],
            "executed": False,
            "detail": "plan only: direct `ip link` "
                      "needs root; prefer NM "
                      "connection MTU (set_mtu) so the "
                      "setting persists predictably"}
