"""Studio preferences (Phase 28).

XDG config ~/.config/dayoos/studio.json (env overrides
DAYO_STUDIO_HOME/DATA): recent projects, last-opened
project, default template, designer grid, extension
states. No credentials ever.
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "studio.json"
DESIGN_FORMAT_VERSION = 1


class ConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_STUDIO_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_STUDIO_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "studio"


def config_path():
    return config_home() / CONFIG_NAME


def default_state():
    return {
        "recent_projects": [],
        "last_project": None,
        "default_template": "visual-qt-app",
        "designer_grid": 8,
        "extensions": {},
        "recent_limit": 10,
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise ConfigError(
                f"unreadable studio config {cfg_path}: "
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


def remember_project(project_dir, state=None):
    state = state or load_state()
    text = str(Path(project_dir).expanduser())
    recent = [text] + [p for p in
                       state.get("recent_projects") or []
                       if p != text]
    limit = int(state.get("recent_limit") or 10)
    state["recent_projects"] = recent[:limit]
    state["last_project"] = text
    save_state(state)
    return state["recent_projects"]
