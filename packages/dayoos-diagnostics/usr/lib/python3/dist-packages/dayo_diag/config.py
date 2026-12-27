"""Diagnostics preferences (Phase 27).

XDG config ~/.config/dayoos/diagnostics.json (env
overrides DAYO_DIAG_HOME/DATA). Holds refresh interval,
alert toggles + dedup window, thresholds, history caps.
No credentials are ever stored here. There is no
background daemon: alerts are evaluated when the app
runs or via `dayo-diagnostics alerts-check`.
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "diagnostics.json"

# Statuses used across dashboard/health synthesis.
STATUSES = ("normal", "warning", "critical", "unknown",
            "not_supported")
STATUS_RANK = {"normal": 0, "unknown": 1,
               "not_supported": 1, "warning": 2,
               "critical": 3}


class ConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_DIAG_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_DIAG_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "diagnostics"


def config_path():
    return config_home() / CONFIG_NAME


def default_state():
    return {
        "refresh_seconds": 2,
        "history_limit": 200,
        "alerts_enabled": True,
        "alert_dedup_window_seconds": 1800,
        "alerts": {
            "critical_errors": True,
            "low_storage": True,
            "overheating": True,
            "failed_services": True,
            "disk_health": True,
            "battery": True,
            "network_disconnect": True,
            "memory_pressure": True,
            "app_crashes": True,
        },
        "thresholds": {
            "cpu_warn_pct": 85.0,
            "cpu_critical_pct": 97.0,
            "memory_warn_pct": 85.0,
            "memory_critical_pct": 95.0,
            "swap_warn_pct": 50.0,
            "load_warn_per_cpu": 1.5,
            "low_storage_free_pct": 10.0,
            "temp_warn_c": 80,
            "temp_critical_c": 95,
            "battery_warn_pct": 20,
            "battery_critical_pct": 10,
        },
        "report_sections": [
            "os", "hardware", "boot", "services",
            "resources", "storage", "network",
            "errors", "findings"],
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise ConfigError(
                f"unreadable diagnostics config "
                f"{cfg_path}: {exc}") from exc
        if isinstance(raw, dict):
            for key in state:
                if key in raw:
                    state[key] = raw[key]
    return state


def save_state(state, path=None):
    cfg_path = Path(path) if path else config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True,
                          mode=0o700)
    tmp = cfg_path.with_suffix(".tmp")
    with tmp.open("w") as fh:
        fh.write(json.dumps(state, indent=2) + "\n")
    tmp.chmod(0o600)
    tmp.replace(cfg_path)


def worst_status(statuses):
    """Worst *verified* status (normal/warning/critical).
    unknown/not_supported never count as evidence either
    way: with no verified area the verdict is unknown."""
    verified = [s for s in statuses
                if s in ("normal", "warning",
                         "critical")]
    if not verified:
        return "unknown"
    return max(verified, key=lambda s: STATUS_RANK[s])
