"""Dayo Gaming configuration (Phase 18).

Settings live in ``~/.config/dayoos-gaming/config.json``
(overrides: ``DAYO_GAMING_HOME``, ``DAYO_GAMING_DATA``).
Defaults are conservative: overlays off, ProtonDB lookups off
(opt-in network), media folders = the user's standard XDG
media dirs (scanned only when the user opens Entertainment).
"""

import copy
import json
import os
from pathlib import Path


def config_home():
    override = os.environ.get("DAYO_GAMING_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos-gaming"


def data_home():
    override = os.environ.get("DAYO_GAMING_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos-gaming"


def config_path():
    return config_home() / "config.json"


def _default_media_folders():
    home = Path.home()
    return [str(home / name) for name in ("Videos", "Music",
                                          "Pictures")]


DEFAULT_CONFIG = {
    "launch": {
        "use_gamemode": False,
        "use_mangohud": False,
        "use_gamescope": False,
        "use_vkbasalt": False,
        "gamescope_args": "",
    },
    "protondb": {
        "enabled": False,
        "base_url": "https://www.protondb.com",
        "cache_ttl_hours": 168,
        "min_interval_seconds": 2,
    },
    "media_folders": _default_media_folders(),
    "steam_roots": [],
    "gaming_mode": {
        "power_profile": "performance",
    },
}


def _deep_merge(base, overlay):
    merged = copy.deepcopy(base)
    for key, value in (overlay or {}).items():
        if (isinstance(value, dict) and isinstance(merged.get(key), dict)):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_config(path=None):
    cfg_file = Path(path) if path else config_path()
    try:
        stored = json.loads(cfg_file.read_text())
        if not isinstance(stored, dict):
            stored = {}
    except Exception:  # noqa: BLE001
        stored = {}
    return _deep_merge(DEFAULT_CONFIG, stored)


def save_config(config, path=None):
    cfg_file = Path(path) if path else config_path()
    cfg_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = cfg_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")
    tmp.replace(cfg_file)
    return cfg_file


def default_config():
    return copy.deepcopy(DEFAULT_CONFIG)
