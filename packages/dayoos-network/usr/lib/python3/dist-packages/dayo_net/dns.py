"""DNS management (§7).

Dayo ISO has no systemd-resolved; NetworkManager owns
/etc/resolv.conf from per-connection settings. Dayo
therefore *reads* resolv.conf + NM device state and
*writes* DNS only as NM connection settings — the same
place plasma-nm writes. No provider is hardcoded; custom
servers are the user's explicit choice, with privacy
trade-offs stated in results. Cache flushing uses
resolvectl/nscd only when those services actually exist.
"""

import socket
from pathlib import Path

from . import audit, ethernet as _eth, nmcli as _nm, proc as _proc

RESOLV_CONF = Path("/etc/resolv.conf")
PRIVACY_NOTE = (
    "Custom DNS sends your lookups to that resolver's "
    "operator (they can log/query-pattern your activity "
    "and may filter/block domains). Automatic DNS uses "
    "your network's resolver (router/ISP). Choose "
    "deliberately; DoT/DoH depends on resolver support.")


class DnsError(Exception):
    pass


def read_resolv_conf(path=None):
    p = Path(path) if path else RESOLV_CONF
    servers, searches = [], []
    try:
        lines = p.read_text(errors="ignore").splitlines()
    except OSError:
        return {"servers": [], "search_domains": [],
                "path": str(p), "available": False}
    for line in lines:
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "nameserver":
            servers.append(parts[1])
        elif len(parts) >= 2 and parts[0] == "search":
            searches.extend(parts[1:])
    return {"servers": servers, "search_domains": searches,
            "path": str(p), "available": True}


def active(runner=None, resolv_path=None):
    conf = read_resolv_conf(resolv_path)
    nm_dns = {}
    if _nm.available(runner):
        try:
            for dev in _nm.devices(runner=runner)["devices"]:
                try:
                    detail = _nm.device_detail(
                        dev["device"], runner=runner)
                except _nm.NmError:
                    continue
                dns = detail.get("IP4.DNS") or \
                    detail.get("IP6.DNS")
                if dns:
                    nm_dns[dev["device"]] = dns
        except _nm.NmError:
            pass
    return {
        "resolv_conf": conf,
        "per_device_nm": nm_dns,
        "managed_by": ("NetworkManager (no systemd-"
                       "resolved in Dayo ISO)" if nm_dns
                       or _nm.available(runner) else
                       "unknown — see resolv.conf"),
        "privacy_note": PRIVACY_NOTE,
    }


def set_connection_dns(connection, servers=(),
                       search_domains=(), automatic=False,
                       family="ipv4", confirm=False,
                       runner=None, backup_dir=None):
    if not confirm:
        raise DnsError(
            "changing DNS requires explicit confirmation")
    if family not in ("ipv4", "ipv6"):
        raise DnsError("family must be ipv4 or ipv6")
    if automatic:
        settings = [(f"{family}.dns", ""),
                    (f"{family}.ignore-auto-dns", "false"),
                    (f"{family}.dns-search", "")]
    else:
        cleaned = _eth.validate_dns(servers)
        if not cleaned:
            raise DnsError(
                "custom DNS needs at least one server, "
                "or choose automatic")
        settings = [(f"{family}.dns", " ".join(cleaned)),
                    (f"{family}.ignore-auto-dns", "true")]
        if search_domains:
            settings.append(
                (f"{family}.dns-search",
                 " ".join(search_domains)))
    result = _eth.apply_settings(
        connection, settings, confirm=True,
        runner=runner, backup_dir=backup_dir)
    audit.history("dns.set", connection, family=family,
                  automatic=bool(automatic))
    return {**result, "dns": settings,
            "privacy_note": PRIVACY_NOTE}


def flush_cache(runner=None):
    """Flush only when a cache service actually exists."""
    for argv, label in (
            (["resolvectl", "flush-caches"],
             "systemd-resolved"),
            (["nscd", "-i", "hosts"], "nscd")):
        tool = _proc.which(argv[0])
        if tool or runner is not None:
            try:
                rc, out, err = _proc.run(
                    [tool or argv[0], *argv[1:]],
                    timeout=15, runner=runner)
            except _proc.ProcError as exc:
                return {"flushed": False, "via": label,
                        "detail": str(exc)}
            if rc == 0:
                audit.history("dns.flush", label)
                return {"flushed": True, "via": label,
                        "detail": out.strip()[:200]}
            return {"flushed": False, "via": label,
                    "detail": f"rc={rc}: "
                              f"{(err or out).strip()[:200]}"}
    return {"flushed": False, "via": None,
            "detail": "no systemd-resolved or nscd "
                      "cache service detected on this "
                      "system (nothing to flush; NM/glibc "
                      "caching is per-process)"}


def lookup(hostname, runner=None):
    """Resolve via the system resolver (getaddrinfo)."""
    if not hostname or any(c.isspace() for c in hostname):
        raise DnsError(f"invalid hostname {hostname!r}")
    try:
        infos = socket.getaddrinfo(hostname, None)
    except (socket.gaierror, UnicodeError) as exc:
        return {"hostname": hostname, "ok": False,
                "detail": f"resolution failed: {exc}"}
    addrs = sorted({info[4][0] for info in infos})
    return {"hostname": hostname, "ok": True,
            "addresses": addrs}
