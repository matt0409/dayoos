"""Local device registry (Phase 21, §4).

This device's identity (persistent UUID + user-chosen name)
and the list of *paired* devices (from LAN pairing, §8) are
stored locally. With a Dayo ID issuer configured, a
registration payload can be built for the issuer — the SDK
never invents a Dayo-operated device service: partner
devices appear here only after real pairing, and their
"status" is last-seen from real contact, never fabricated
online state.
"""

import json
import platform
import secrets
import time
from pathlib import Path

from . import audit, config as _cfg


def _registry_path():
    return _cfg.data_home() / "devices.json"


def _load():
    path = _registry_path()
    if path.is_file():
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            pass
    return {"this_device": None, "paired": {}}


def _save(data):
    path = _registry_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def this_device(config=None):
    """Persistent identity for this install (created once)."""
    data = _load()
    if not data.get("this_device"):
        cfg = config or _cfg.load_config()
        name = ((cfg.get("sharing") or {}).get("device_name")
                or "")
        if not name:
            name = platform.node() or "Dayo device"
        data["this_device"] = {
            "id": secrets.token_hex(16),
            "name": name,
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                     time.gmtime()),
            "last_sync": None,
        }
        _save(data)
        audit.record("device.registered", name,
                     device_id=data["this_device"]["id"])
    return data["this_device"]


def rename(name, config=None):
    if not name or not str(name).strip():
        raise ValueError("device name required")
    data = _load()
    device = this_device(config=config)
    device["name"] = str(name).strip()[:80]
    data["this_device"] = device
    _save(data)
    audit.record("device.renamed", device["name"])
    return device


def note_sync():
    data = _load()
    device = this_device()
    device["last_sync"] = time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    data["this_device"] = device
    _save(data)
    return device


def pair(peer_id, peer_name, address=""):
    """Record a paired peer (after successful pairing §8)."""
    data = _load()
    data["paired"][peer_id] = {
        "id": peer_id, "name": peer_name,
        "address": address,
        "paired_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                   time.gmtime()),
        "last_seen": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                   time.gmtime()),
    }
    _save(data)
    audit.record("device.paired", peer_name,
                 peer_id=peer_id)
    return data["paired"][peer_id]


def touch(peer_id):
    data = _load()
    peer = data["paired"].get(peer_id)
    if peer:
        peer["last_seen"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _save(data)
    return peer


def unpair(peer_id):
    data = _load()
    removed = data["paired"].pop(peer_id, None)
    _save(data)
    audit.record("device.unpaired", str(peer_id),
                 existed=removed is not None)
    return {"removed": removed is not None}


def list_devices():
    data = _load()
    this = this_device()
    return {
        "this_device": this,
        "paired": list(data["paired"].values()),
        "detail": "Paired devices appear only after real "
                  "LAN pairing; 'last_seen' is from actual "
                  "contact — Dayo shows no fabricated "
                  "online status.",
    }


def registration_payload(config=None):
    """What *would* be sent to a configured issuer's device
    endpoint. Built locally; sent only by account flows the
    user initiates (no silent registration)."""
    device = this_device(config=config)
    return {
        "device_id": device["id"],
        "name": device["name"],
        "os": platform.system(),
        "kernel": platform.release(),
        "dayo_version": _dayo_version(),
        "registered_at": device["created"],
        "note": "Payload built locally. Delivery requires "
                "your configured OIDC issuer's device "
                "endpoint (none operated by Dayo).",
    }


def _dayo_version():
    try:
        text = Path("/usr/share/dayoos/VERSION").read_text(
            errors="ignore").strip()
        return text.splitlines()[0] if text else None
    except OSError:
        return None
