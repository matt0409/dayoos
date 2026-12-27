"""Accessibility state config (Phase 23).

XDG config at ~/.config/dayoos/accessibility.json (env
overrides DAYO_ACCESS_HOME / DAYO_ACCESS_DATA). Stores
Dayo's accessibility *settings intent* (the schema in
settings.py), custom profiles, and feature toggles.
Defaults reproduce a stock Plasma desktop: everything
at platform defaults, nothing auto-started.
"""

import json
import os
from pathlib import Path

from . import settings as _settings

CONFIG_NAME = "accessibility.json"


class AccessConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_ACCESS_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_ACCESS_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "accessibility"


def config_path():
    return config_home() / CONFIG_NAME


def default_state():
    return {
        "settings": dict(_settings.SCHEMA_DEFAULTS),
        "custom_profiles": {},
        "active_profile": None,
        "tts": {"engine": "", "voice": "", "rate": 175,
                "pitch": 50, "volume": 100},
        "stt": {"engine": "", "model": "", "language": "",
                "keep_recordings": False},
        "hearing": {"visual_alerts": False, "flash": False,
                    "duration_s": 5, "persistent": False},
        "cognitive": {"simplified_notifications": False,
                      "min_interval_s": 0, "focus_mode": False,
                      "simple_explanations": False},
        "osk": {"scale": 1.0, "always_on_top": True,
                "layout": "en"},
        "screen_reader_autostart": False,
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise AccessConfigError(
                f"unreadable accessibility config "
                f"{cfg_path}: {exc}") from exc
        if isinstance(raw, dict):
            for key, value in raw.items():
                if key == "settings" and isinstance(value, dict):
                    merged = dict(state["settings"])
                    for skey, sval in value.items():
                        if skey in merged:
                            merged[skey] = sval
                    state["settings"] = merged
                elif key in state:
                    if isinstance(value, dict) \
                            and isinstance(state[key], dict):
                        merged = dict(state[key])
                        merged.update(value)
                        state[key] = merged
                    else:
                        state[key] = value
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
