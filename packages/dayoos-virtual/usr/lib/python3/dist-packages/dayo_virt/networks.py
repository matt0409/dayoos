"""Virtual network management (Phase 29 §10).

Libvirt networks (NAT/isolated via generated XML,
bridged only onto an existing host bridge with explicit
confirmation) and Podman networks for containers.
Exposure is never silent: bridged/public configurations
and published ports need explicit confirmation, and
host networking is never reconfigured behind the
user's back (NetworkManager stays Phase 25's domain).
"""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.dom import minidom

from . import audit, config as _cfg, proc as _proc

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class NetworkError(Exception):
    pass


def _virsh(args, runner=None, timeout=60):
    virsh = _proc.which("virsh")
    if not virsh and runner is None:
        raise NetworkError(
            "virsh not installed — network management "
            "unavailable")
    uri = _cfg.load_state().get("virsh_uri",
                                "qemu:///session")
    try:
        return _proc.run(
            [virsh or "virsh", "-c", uri, *args],
            timeout=timeout, runner=runner)
    except _proc.ProcError as exc:
        raise NetworkError(str(exc)) from exc


def build_network_xml(name, mode="nat", bridge=None,
                      subnet="192.168.100.0/24"):
    """Libvirt network XML for nat/isolated/bridge."""
    name = str(name or "").strip()
    if not _NAME_RE.match(name):
        raise NetworkError(f"invalid network name "
                           f"{name!r}")
    root = ET.Element("network")
    ET.SubElement(root, "name").text = name
    if mode == "nat":
        ET.SubElement(root, "forward", mode="nat")
    elif mode == "isolated":
        pass  # no forward element = isolated
    elif mode == "bridged":
        if not bridge:
            raise NetworkError(
                "bridged mode needs an existing host "
                "bridge name")
        ET.SubElement(root, "forward", mode="bridge")
        ET.SubElement(root, "bridge", name=bridge)
        return minidom.parseString(
            ET.tostring(root)).toprettyxml(indent="  ")
    else:
        raise NetworkError(
            f"unknown mode {mode!r} (nat|isolated|bridged)")
    ip = ET.SubElement(root, "ip",
                       address=subnet.split("/")[0]
                       .rsplit(".", 1)[0] + ".1",
                       netmask="255.255.255.0")
    dhcp = ET.SubElement(ip, "dhcp")
    base = subnet.split("/")[0].rsplit(".", 1)[0]
    ET.SubElement(dhcp, "range",
                  start=f"{base}.2", end=f"{base}.254")
    return minidom.parseString(
        ET.tostring(root)).toprettyxml(indent="  ")


def list_networks(runner=None):
    rc, out, err = _virsh(["net-list", "--all"],
                          runner=runner)
    if rc != 0:
        raise NetworkError((err or out).strip()[:300])
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[1] in (
                "active", "inactive"):
            rows.append({
                "name": " ".join(parts[-1:]),
                "state": parts[1],
                "autostart": parts[2] if len(parts) > 3
                else ""})
    return {"networks": rows}


def network_info(name, runner=None):
    rc, out, err = _virsh(["net-info", name],
                          runner=runner)
    if rc != 0:
        raise NetworkError((err or out).strip()[:300])
    fields = {}
    for line in out.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip().lower()
                   .replace(" ", "_")] = value.strip()
    return {"name": name, "info": fields}


def create_network(name, mode="nat", bridge=None,
                   subnet="192.168.100.0/24",
                   confirm_exposed=False, runner=None):
    if mode == "bridged" and not confirm_exposed:
        raise NetworkError(
            "bridged networking attaches guests to your "
            "LAN — explicit confirmation required "
            "(confirm_exposed=True)")
    xml_text = build_network_xml(name, mode, bridge,
                                 subnet)
    ndir = _cfg.networks_dir()
    ndir.mkdir(parents=True, exist_ok=True)
    target = ndir / f"{name}.xml"
    if target.exists():
        raise NetworkError(
            f"network definition already exists: "
            f"{target}")
    target.write_text(xml_text)
    rc, out, err = _virsh(["net-define", str(target)],
                          runner=runner)
    if rc != 0:
        raise NetworkError(
            f"net-define failed: "
            f"{(err or out).strip()[:300]}")
    audit.record("net.create", name, mode=mode,
                 exposed=mode == "bridged")
    if mode == "bridged":
        rc, out, err = _virsh(["net-start", name],
                              runner=runner)
    return {"created": name, "mode": mode,
            "xml": str(target),
            "started": mode == "bridged" and rc == 0}


def start_network(name, runner=None):
    rc, out, err = _virsh(["net-start", name],
                          runner=runner)
    if rc != 0:
        raise NetworkError((err or out).strip()[:300])
    audit.record("net.start", name)
    return {"started": name}


def destroy_network(name, runner=None):
    rc, out, err = _virsh(["net-destroy", name],
                          runner=runner)
    if rc != 0:
        raise NetworkError((err or out).strip()[:300])
    audit.record("net.destroy", name)
    return {"destroyed": name}


def delete_network(name, confirm=False, runner=None):
    if not confirm:
        raise NetworkError(
            "deleting a network requires explicit "
            "confirmation")
    rc, out, err = _virsh(["net-destroy", name],
                          runner=runner)
    rc, out, err = _virsh(["net-undefine", name],
                          runner=runner)
    if rc != 0:
        raise NetworkError(
            f"net-undefine failed: "
            f"{(err or out).strip()[:300]}")
    target = _cfg.networks_dir() / f"{name}.xml"
    if target.is_file():
        target.unlink()
    audit.record("net.delete", name)
    return {"deleted": name}


def host_bridges(runner=None):
    """Existing host bridges via `ip` (read-only)."""
    ip = _proc.which("ip")
    if not ip and runner is None:
        return {"bridges": [],
                "detail": "ip tool not found"}
    try:
        rc, out, err = _proc.run(
            [ip or "ip", "-j", "link", "show"],
            timeout=30, runner=runner)
    except _proc.ProcError as exc:
        return {"bridges": [], "detail": str(exc)}
    bridges = []
    try:
        for iface in json.loads(out or "[]"):
            if iface.get("linkinfo", {}) \
                    .get("info_kind") == "bridge":
                bridges.append(iface.get("ifname"))
    except ValueError:
        for line in out.splitlines():
            match = re.search(r"^\d+:\s+([^\s:@]+)",
                              line)
            if match:
                bridges.append(match.group(1))
    return {"bridges": bridges,
            "detail": f"{len(bridges)} bridge(s)"}


def host_overview(runner=None):
    """Phase 25 host-network context (delegated)."""
    try:
        import importlib
        import sys
        from pathlib import Path as _P
        mod = None
        try:
            mod = importlib.import_module(
                "dayo_net.engine")
        except Exception:  # noqa: BLE001
            here = _P(__file__).resolve()
            cand = here.parents[6] / "dayoos-network" \
                / "usr" / "lib" / "python3" \
                / "dist-packages"
            if (cand / "dayo_net").is_dir():
                sys.path.insert(0, str(cand))
                mod = importlib.import_module(
                    "dayo_net.engine")
        if mod is None:
            raise ImportError("dayo_net unavailable")
        return {"source": "dayo-network",
                "overview": mod.overview(
                    runner=runner)}
    except Exception as exc:  # noqa: BLE001
        return {"source": "unavailable",
                "detail": f"Phase 25 Network Center "
                          f"not importable: {exc}"}
