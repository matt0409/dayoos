"""Smart Home configuration (Phase 22).

XDG config at ~/.config/dayoos/smarthome.json (env
overrides DAYO_SMARTHOME_HOME / DAYO_SMARTHOME_DATA).
Every integration is disabled and unconfigured by
default; no endpoint, credential, or address is ever
invented. Secrets never live here — see credentials.py.
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "smarthome.json"

# Privacy toggles (all off by default).
PRIVACY_KEYS = (
    "home_assistant",
    "mqtt",
    "lan_discovery",
    "bluetooth_scan",
    "zigbee",
    "matter_experimental",
)

DEFAULT_CONFIG = {
    "homeassistant": {
        "enabled": False,
        "base_url": "",           # e.g. http://homeassistant.local:8123
        "verify_tls": True,
    },
    "mqtt": {
        "enabled": False,
        "host": "",
        "port": 1883,
        "username": "",
        "use_tls": False,
        "verify_tls": True,
        "ca_file": "",
        "client_id": "dayo-smarthome",
        # Publishing is refused outside these prefixes.
        "publish_prefixes": [],
        # Subscriptions are explicit too (HA discovery default).
        "subscribe_topics": ["homeassistant/#"],
    },
    "discovery": {
        # Permission to run LAN discovery scans at all.
        "enabled": False,
        "ssdp_timeout_s": 3,
    },
    "bluetooth": {
        "enabled": False,          # gate for active BLE scans
    },
    "zigbee": {
        "enabled": False,
        "bridge_prefix": "zigbee2mqtt",
    },
    "matter": {
        "enabled": False,          # experimental
    },
    "notifications": {
        "device_status": False,
        "automations": False,
    },
    "camera_grant": False,         # explicit camera authorization
    "favorites": [],
}


class SmartHomeConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_SMARTHOME_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_SMARTHOME_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "smarthome"


def config_path():
    return config_home() / CONFIG_NAME


def _deep_merge(base, overlay):
    merged = dict(base)
    for key, value in (overlay or {}).items():
        if isinstance(value, dict) \
                and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        elif key in merged:
            merged[key] = value
    return merged


def load_config(path=None):
    cfg_path = Path(path) if path else config_path()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise SmartHomeConfigError(
                f"unreadable smart-home config {cfg_path}: "
                f"{exc}") from exc
        if isinstance(raw, dict):
            return _deep_merge(DEFAULT_CONFIG, raw)
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(config, path=None):
    cfg_path = Path(path) if path else config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True,
                          mode=0o700)
    tmp = cfg_path.with_suffix(".tmp")
    with tmp.open("w") as fh:
        fh.write(json.dumps(config, indent=2) + "\n")
    tmp.chmod(0o600)
    tmp.replace(cfg_path)


_PRIVACY_MAP = {
    "home_assistant": ("homeassistant", "enabled"),
    "mqtt": ("mqtt", "enabled"),
    "lan_discovery": ("discovery", "enabled"),
    "bluetooth_scan": ("bluetooth", "enabled"),
    "zigbee": ("zigbee", "enabled"),
    "matter_experimental": ("matter", "enabled"),
}


def privacy_enabled(config, key):
    section, field = _PRIVACY_MAP[key]
    return bool((config.get(section) or {}).get(field))
