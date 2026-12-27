"""Ethernet configuration (§4) with strict validation.

Plans are validated with `ipaddress` (address/prefix,
gateway inside subnet, DNS syntax) *before* any nmcli
call. Applying snapshots the current connection settings
to a per-user backup file and returns rollback settings;
callers must confirm with our disconnect warning shown.
Nothing here touches interfaces directly — NM applies.
"""

import ipaddress
import time
from pathlib import Path

from . import audit, config as _cfg, nmcli as _nm


class EthernetError(Exception):
    pass


def validate_dns(servers):
    cleaned = []
    for server in servers or []:
        text = str(server).strip()
        if not text:
            continue
        try:
            ipaddress.ip_address(text)
        except ValueError as exc:
            raise EthernetError(
                f"invalid DNS server {server!r}") from exc
        if text not in cleaned:
            cleaned.append(text)
    return cleaned


def validate_static(address_cidr, gateway=None,
                    dns=(), dns_search=()):
    """address_cidr: '192.168.1.50/24'. Returns plan."""
    try:
        iface = ipaddress.ip_interface(address_cidr)
    except ValueError as exc:
        raise EthernetError(
            f"invalid address/prefix {address_cidr!r} "
            f"(expected e.g. 192.168.1.50/24)") from exc
    network = iface.network
    addr = iface.ip
    if network.prefixlen <= 30 and addr.version == 4:
        if addr == network.network_address:
            raise EthernetError(
                "address is the network address, not a "
                "usable host address")
        if addr == network.broadcast_address:
            raise EthernetError(
                "address is the broadcast address, not "
                "a usable host address")
    gw = None
    if gateway:
        try:
            gw = ipaddress.ip_address(gateway)
        except ValueError as exc:
            raise EthernetError(
                f"invalid gateway {gateway!r}") from exc
        if gw.version != addr.version:
            raise EthernetError(
                "gateway family does not match address")
        if gw not in network:
            raise EthernetError(
                f"gateway {gw} is outside {network}")
        if gw == addr:
            raise EthernetError(
                "gateway equals the host address")
    return {
        "address": str(iface),
        "gateway": str(gw) if gw else None,
        "dns": validate_dns(dns),
        "dns_search": [str(s).strip() for s in dns_search
                       if str(s).strip()],
        "family": "ipv4" if addr.version == 4 else "ipv6",
        "network": str(network),
    }


def static_settings(plan):
    fam = plan["family"]
    settings = [
        (f"{fam}.method", "manual"),
        (f"{fam}.addresses", plan["address"]),
    ]
    if plan.get("gateway"):
        settings.append((f"{fam}.gateway", plan["gateway"]))
    if plan.get("dns"):
        settings.append((f"{fam}.dns",
                         " ".join(plan["dns"])))
        settings.append((f"{fam}.ignore-auto-dns", "true"))
    if plan.get("dns_search"):
        settings.append((f"{fam}.dns-search",
                         " ".join(plan["dns_search"])))
    return settings


def dhcp_settings(family="ipv4"):
    return [
        (f"{family}.method", "auto"),
        (f"{family}.addresses", ""),
        (f"{family}.gateway", ""),
        (f"{family}.dns", ""),
        (f"{family}.ignore-auto-dns", "false"),
    ]


def snapshot(connection, runner=None, backup_dir=None):
    """Save current IPv4 settings for rollback."""
    shown = _nm.show_connection(connection, runner=runner)
    keys = ("ipv4.method", "ipv4.addresses",
            "ipv4.gateway", "ipv4.dns",
            "ipv4.ignore-auto-dns", "ipv4.dns-search",
            "ipv6.method", "ipv6.addresses",
            "ipv6.gateway", "ipv6.dns")
    data = {k: shown.get(k, "") for k in keys}
    dest_dir = Path(backup_dir) if backup_dir else \
        _cfg.data_home() / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = time.strftime("%Y%m%d%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_."
                   else "_" for c in connection)[:60]
    path = dest_dir / f"{stamp}-{safe}.json"
    import json
    path.write_text(json.dumps(
        {"connection": connection, "settings": data},
        indent=2) + "\n")
    return {"backup": str(path), "settings": data}


def rollback_settings(snapshot_settings):
    settings = []
    for key in ("ipv4.method", "ipv4.addresses",
                "ipv4.gateway", "ipv4.dns",
                "ipv4.ignore-auto-dns", "ipv4.dns-search",
                "ipv6.method", "ipv6.addresses",
                "ipv6.gateway", "ipv6.dns"):
        if key in snapshot_settings:
            settings.append((key, snapshot_settings[key]))
    return settings


DISCONNECT_WARNING = (
    "Applying IP settings may disconnect this session "
    "(address/gateway/DNS change). A pre-change backup "
    "is saved and rollback settings are returned; keep "
    "this window open until connectivity is confirmed.")


def apply_settings(connection, settings, confirm=False,
                   runner=None, backup_dir=None):
    if not confirm:
        raise EthernetError(
            "applying network settings requires explicit "
            "confirmation (may disconnect this session)")
    snap = snapshot(connection, runner=runner,
                    backup_dir=backup_dir)
    result = _nm.modify_connection(
        connection, settings, runner=runner)
    audit.history("ethernet.apply", connection,
                  backup=snap["backup"])
    audit.record("ethernet.apply", connection)
    return {
        **result, "applied": True,
        "backup": snap["backup"],
        "previous": snap["settings"],
        "rollback_settings": rollback_settings(
            snap["settings"]),
        "warning": DISCONNECT_WARNING,
        "note": "settings staged in NetworkManager; "
                "reactivate the connection (or reboot) "
                "to apply, then verify connectivity",
    }


def set_static(connection, address_cidr, gateway=None,
               dns=(), dns_search=(), confirm=False,
               runner=None, backup_dir=None):
    plan = validate_static(address_cidr, gateway, dns,
                           dns_search)
    result = apply_settings(
        connection, static_settings(plan),
        confirm=confirm, runner=runner,
        backup_dir=backup_dir)
    return {**result, "plan": plan}


def set_dhcp(connection, family="ipv4", confirm=False,
             runner=None, backup_dir=None):
    if family not in ("ipv4", "ipv6"):
        raise EthernetError("family must be ipv4 or ipv6")
    return apply_settings(
        connection, dhcp_settings(family),
        confirm=confirm, runner=runner,
        backup_dir=backup_dir)
