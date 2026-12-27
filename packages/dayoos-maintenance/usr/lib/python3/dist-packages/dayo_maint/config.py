"""Dayo Maintenance configuration (Phase 19).

Stored at ``~/.config/dayoos-maintenance/config.json``
(overrides: ``DAYO_MAINT_HOME``, ``DAYO_MAINT_DATA``).
Defaults are conservative: automatic tasks off beyond
reporting, notifications on for critical only, conservative
disk thresholds, temp cleanup ages generous.
"""

import copy
import json
import os
from pathlib import Path


def config_home():
    override = os.environ.get("DAYO_MAINT_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos-maintenance"


def data_home():
    override = os.environ.get("DAYO_MAINT_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos-maintenance"


def config_path():
    return config_home() / "config.json"


DEFAULT_CONFIG = {
    "thresholds": {
        "disk_warn_percent": 85,
        "disk_critical_percent": 95,
        "ram_warn_percent": 90,
        "ram_critical_percent": 97,
        "load_warn_per_core": 1.5,
        "temp_warn_c": 85,
        "temp_critical_c": 100,
        "backup_max_age_days": 14,
        "battery_warn_percent": 20,
    },
    "tasks": {
        # task id -> enabled in *scheduled* presets (manual runs
        # are always available; admin deletions still confirm).
        "tmp-clean": True,
        "app-cache-clean": True,
        "pkg-cache-clean": False,
        "log-retention": False,
        "orphan-detect": True,
        "backup-verify": True,
        "update-check": True,
        "service-diagnostics": True,
    },
    "cleanup": {
        "tmp_min_age_days": 7,
        "cache_min_age_days": 30,
        "journal_keep_days": 30,
    },
    "notifications": {
        "enabled": True,
        "critical": True,
        "warning": False,
        "failed_backup": True,
        "low_disk": True,
        "crash_loop": True,
        "failed_update": True,
        "pending_recovery": True,
        "end_of_support": True,
        "throttle_minutes": 720,
    },
    "scheduler": {
        "daily_enabled": False,
        "weekly_enabled": False,
        "monthly_enabled": False,
        "daily_at": "03:00",
        "weekly_day": "Sun",
        "weekly_at": "03:30",
        "monthly_day": "1",
        "monthly_at": "04:00",
    },
    "backup_destinations": [],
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
