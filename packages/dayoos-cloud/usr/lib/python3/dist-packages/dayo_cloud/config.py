"""Dayo Cloud configuration.

Stored at ~/.config/dayoos/cloud.json. Defaults are
conservative: every integration OFF, no endpoints, no
credentials, no auto-sync. Atomic writes; unknown keys
from newer versions are preserved (deep merge)."""

import copy
import json
import os
from pathlib import Path


class CloudConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_CLOUD_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_CLOUD_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "cloud"


def config_path():
    return config_home() / "cloud.json"


DEFAULT_CONFIG = {
    # Dayo ID (OIDC client): no issuer configured by default —
    # there is no Dayo-operated backend (§2).
    "account": {
        "enabled": False,
        "issuer": "",            # e.g. https://idp.example.com
        "client_id": "",
        "scopes": ["openid", "profile"],
    },
    # File sync provider: local folder or WebDAV URL.
    "sync": {
        "enabled": False,
        "provider": "local",     # local | webdav | none
        "local_root": "",        # user-chosen mirror directory
        "webdav_url": "",        # https://server/remote.php/dav/files/user/
        "webdav_username": "",
        "folders": [],           # relative dirs that sync
        "paused": False,
        "max_file_mb": 512,
    },
    # Settings sync: only these categories can sync.
    "settings_sync": {
        "enabled": False,
        "categories": {
            "kde_globals": False,
            "wallpaper": False,
            "fonts": False,
        },
    },
    # Cloud backup via Phase 6 destinations / WebDAV upload.
    "backup": {
        "enabled": False,
        "provider": "none",      # none | webdav | mounted-folder
        "webdav_url": "",
        "webdav_username": "",
        "remote_path": "dayo-backups",
    },
    # LAN device sharing + clipboard/notifications over it.
    "sharing": {
        "enabled": False,
        "device_name": "",
        "announce": False,       # UDP discovery announce
        "clipboard_sync": False,
        "device_notifications": False,
        "auto_accept_paired": False,  # files still need confirm
    },
    # Remote access: policy only, off, never a hidden listener.
    "remote_access": {
        "enabled": False,
        "wireguard": False,
        "ssh": False,
        "allow_health_report_requests": False,
    },
}

# Separate privacy toggles (§13) — keyed independently.
PRIVACY_KEYS = (
    "cloud_backup", "settings_sync", "file_sync",
    "device_discovery", "clipboard_sync",
    "remote_access", "notification_sync",
)


def _deep_merge(base, overlay):
    if not isinstance(base, dict) or not isinstance(overlay, dict):
        return overlay
    out = dict(base)
    for key, value in overlay.items():
        if key in out and isinstance(out[key], dict) \
                and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path=None):
    target = Path(path) if path else config_path()
    stored = {}
    if target.is_file():
        try:
            stored = json.loads(target.read_text())
        except (OSError, ValueError) as exc:
            raise CloudConfigError(
                f"cloud config unreadable: {exc}")
    return _deep_merge(copy.deepcopy(DEFAULT_CONFIG), stored)


def save_config(config, path=None):
    target = Path(path) if path else config_path()
    target.parent.mkdir(parents=True, exist_ok=True,
                        mode=0o700)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, indent=2) + "\n")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(target)


def default_config():
    return copy.deepcopy(DEFAULT_CONFIG)


def privacy_enabled(config, key):
    """Per-feature master toggle (all off unless the user
    enabled them in Privacy settings)."""
    if key not in PRIVACY_KEYS:
        raise CloudConfigError(f"unknown privacy key {key!r}")
    toggles = {
        "cloud_backup": ("backup", "enabled"),
        "settings_sync": ("settings_sync", "enabled"),
        "file_sync": ("sync", "enabled"),
        "device_discovery": ("sharing", "enabled"),
        "clipboard_sync": ("sharing", "clipboard_sync"),
        "remote_access": ("remote_access", "enabled"),
        "notification_sync": ("sharing", "device_notifications"),
    }
    section, field = toggles[key]
    return bool(((config.get(section) or {}).get(field)))
