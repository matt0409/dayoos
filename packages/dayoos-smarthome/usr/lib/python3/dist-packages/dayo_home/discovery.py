"""Controlled local-network discovery (Phase 22, §8).

Requires the discovery permission toggle. Mechanisms:

- SSDP: multicast M-SEARCH; only response headers are
  used (SERVER may carry manufacturer/model; LOCATION is
  recorded as a URL, not fetched in v1). MAC/firmware are
  reported only if a header legitimately contains them —
  SSDP normally does not, so they stay absent: honest.
- DNS-SD/mDNS via `avahi-browse` when Avahi tools are
  installed (not in the sandbox; reported as absent).
- Home Assistant's own discovery is used only via the
  configured HA instance (§3), never by scanning.

Nothing is invented: results mirror exactly what
responded. Sources are labelled 'ssdp' / 'avahi' and
entries are 'discovered (unverified)' until the user
identifies/organizes them in the Center.
"""

import json
import shutil
import socket
import subprocess
import time

from . import config as _cfg

SSDP_ADDR = "239.255.255.250"
SSDP_PORT = 1900


class DiscoveryError(Exception):
    pass


def _require_permission(config):
    cfg = config or _cfg.load_config()
    if not _cfg.privacy_enabled(cfg, "lan_discovery"):
        raise DiscoveryError(
            "LAN discovery is disabled — enable it "
            "explicitly (Integrations → Discovery) before "
            "any network scan runs")


def parse_ssdp_response(raw, source_ip):
    headers = {}
    for line in raw.splitlines():
        if ":" in line:
            name, value = line.split(":", 1)
            headers[name.strip().lower()] = value.strip()
    if not headers:
        return None
    server = headers.get("server", "")
    manufacturer = model = firmware = None
    # Only the parenthesised "Vendor/Version" segment of a
    # SERVER header is treated as a manufacturer hint:
    #   Linux/3.x, UPnP/1.1 (AcmeWidgets/1.0)
    # Without that form we honestly report None rather than
    # guessing from e.g. the OS name. The raw header is
    # always preserved in "server" for the user to judge.
    if "(" in server:
        vendor_part = server.rsplit("(", 1)[-1].rstrip(")")
        if "/" in vendor_part:
            manufacturer = vendor_part.split("/")[0] or None
    return {
        "source": "ssdp",
        "ip": source_ip,
        "usn": headers.get("usn"),
        "st": headers.get("st"),
        "nt": headers.get("nt"),
        "location": headers.get("location"),
        "server": server or None,
        "manufacturer": manufacturer,
        "model": model,
        "firmware": firmware,
        "mac": None,   # not present in SSDP headers — honest
        "verified": False,
        "detail": "discovered (unverified) — identify this "
                  "device in Smart Home Center",
    }


def run_ssdp(timeout=None, target=(SSDP_ADDR, SSDP_PORT),
             config=None):
    """Send M-SEARCH probes and collect replies.

    `target` is overridable for loopback tests."""
    _require_permission(config)
    cfg = config or _cfg.load_config()
    wait = int(timeout if timeout is not None else
               (cfg.get("discovery") or {}).get(
                   "ssdp_timeout_s", 3))
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    except OSError:
        pass
    sock.bind(("", 0))
    sock.settimeout(wait)
    probe = (
        "M-SEARCH * HTTP/1.1\r\n"
        f"HOST: {target[0]}:{target[1]}\r\n"
        'MAN: "ssdp:discover"\r\n'
        f"MX: {max(1, wait)}\r\n"
        "ST: ssdp:all\r\n\r\n")
    try:
        sock.sendto(probe.encode(), target)
    except OSError as exc:
        sock.close()
        raise DiscoveryError(
            f"SSDP probe failed: {exc}") from exc
    found = {}
    deadline = time.time() + wait
    while time.time() < deadline:
        try:
            data, addr = sock.recvfrom(65536)
        except (socket.timeout, OSError):
            break
        record = parse_ssdp_response(
            data.decode(errors="replace"), addr[0])
        if record is None:
            continue
        key = record.get("usn") or record.get("location") \
            or addr[0]
        record["last_seen"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        found[key] = record
    sock.close()
    return sorted(found.values(),
                  key=lambda r: (r.get("ip") or "", str(
                      r.get("st") or "")))


def run_avahi(service_types=("_home-assistant._tcp",),
              timeout=5, config=None):
    """DNS-SD browse via avahi-browse (when installed).

    Parses `-p` machine-readable output: lines starting
    with '=' (resolved) or '+' (new). Returns [] with an
    explanatory record when the tool is absent — handled
    by caller via tool_status()."""
    _require_permission(config)
    tool = shutil.which("avahi-browse")
    if not tool:
        return [], "avahi-browse not installed (package: "
        "avahi-utils)"
    found = []
    for service in service_types:
        try:
            proc = subprocess.run(
                [tool, "-t", "-r", "-p", service],
                capture_output=True, text=True,
                timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            continue
        for line in proc.stdout.splitlines():
            parts = line.split(";")
            if len(parts) >= 9 and parts[0] in ("=", "+"):
                found.append({
                    "source": "avahi",
                    "service_type": service,
                    "name": parts[3] if len(parts) > 3 else None,
                    "host": parts[6] if len(parts) > 6 else None,
                    "ip": parts[7] if len(parts) > 7 else None,
                    "port": parts[8] if len(parts) > 8 else None,
                    "manufacturer": None, "model": None,
                    "mac": None, "firmware": None,
                    "verified": False,
                    "detail": "discovered via mDNS "
                              "(unverified)",
                })
    return found, None


def tool_status():
    return {
        "ssdp": {"available": True,
                 "note": "built-in UDP (headers only)"},
        "avahi-browse": {
            "available": shutil.which("avahi-browse")
            is not None,
            "note": "DNS-SD via Avahi (package: avahi-utils)"},
        "home-assistant-discovery": {
            "available": True,
            "note": "via your configured HA instance only"},
    }


def run_all(config=None, timeout=None):
    """SSDP + Avahi (permission-gated). Returns records with
    per-source honesty notes."""
    _require_permission(config)
    records = []
    errors = []
    try:
        records.extend(run_ssdp(timeout=timeout,
                                config=config))
    except DiscoveryError as exc:
        errors.append(str(exc))
    avahi_records, note = run_avahi(config=config)
    records.extend(avahi_records)
    return {"discovered": records, "errors": errors,
            "tools": tool_status(),
            "avahi_note": note,
            "detail": "only devices that actually responded "
                      "are listed; fields are shown only "
                      "when legitimately obtained"}
