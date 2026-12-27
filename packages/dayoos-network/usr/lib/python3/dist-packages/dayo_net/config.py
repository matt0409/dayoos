"""Network preferences (Phase 25).

XDG config at ~/.config/dayoos/network.json (env
overrides DAYO_NET_HOME / DAYO_NET_DATA): monitor refresh
interval and history cap. Connection settings themselves
live in NetworkManager / Security Center — this file
only stores Network Center's own UI preferences, never
credentials.
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "network.json"


class NetConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_NET_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_NET_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "network"


def config_path():
    return config_home() / CONFIG_NAME


def default_state():
    return {
        # seconds between live counter samples in Monitor
        "monitor_interval_s": 2,
        "history_limit": 200,
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise NetConfigError(
                f"unreadable network config {cfg_path}: "
                f"{exc}") from exc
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
