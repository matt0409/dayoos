"""Language preferences config (Phase 24).

XDG config at ~/.config/dayoos/localization.json (env
overrides DAYO_LANG_HOME / DAYO_LANG_DATA). Stores the
user's language priority chain, independent region,
timezone preference, keyboard layouts, and input method.
English default; region defaults to the language's
home region until changed. No analytics, ever.
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "localization.json"


class LangConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_LANG_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_LANG_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "localization"


def config_path():
    return config_home() / CONFIG_NAME


def default_state():
    return {
        "languages": ["en"],          # priority chain
        "region": "US",               # independent of language
        "timezone": "",               # "" = system-detected
        "keyboard_layouts": ["us"],
        "input_method": "",           # "", "ibus", "fcitx5"
        "week_start": "",             # "", monday..sunday
        "clock24": None,              # None = locale default
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise LangConfigError(
                f"unreadable localization config "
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
