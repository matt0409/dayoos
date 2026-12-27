"""File/Storage preferences (Phase 26).

XDG config ~/.config/dayoos/files.json (env overrides
DAYO_FILES_HOME / DAYO_FILES_DATA): bookmarks, recent
cap, indexing opt-in + approved roots + exclusions,
saved network locations (credential-free), recent and
saved searches. Indexing is OFF by default (§3).
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "files.json"

# Sensitive locations never indexed by default, even
# when a parent root is approved.
DEFAULT_EXCLUSIONS = [
    ".ssh", ".gnupg", ".aws", ".config/google-chrome",
    ".mozilla", ".local/share/keyrings",
    ".password-store", ".pki",
]


class FilesConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_FILES_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_FILES_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "files"


def config_path():
    return config_home() / CONFIG_NAME


def xdg_user_dirs():
    """(key -> Path) from ~/.config/user-dirs.dirs when
    readable; falls back to conventional ~/ names."""
    names = {"Desktop": "Desktop", "Documents": "Documents",
             "Downloads": "Downloads", "Pictures": "Pictures",
             "Videos": "Videos", "Music": "Music"}
    out = {key: Path.home() / name
           for key, name in names.items()}
    cfg = Path.home() / ".config" / "user-dirs.dirs"
    try:
        for line in cfg.read_text(errors="ignore").splitlines():
            if "=" not in line or line.startswith("#"):
                continue
            key, value = line.split("=", 1)
            key = key.strip().removeprefix("XDG_") \
                .removesuffix("_DIR")
            value = value.strip().strip('"')
            if key in out and value:
                out[key] = Path(
                    value.replace("$HOME", str(Path.home())))
    except OSError:
        pass
    return out


def default_state():
    dirs = xdg_user_dirs()
    return {
        "bookmarks": [{"name": "Home",
                       "path": str(Path.home())}] + [
            {"name": key, "path": str(path)}
            for key, path in sorted(dirs.items())],
        "recent_limit": 30,
        "recent_files": [],
        "recent_searches": [],
        "saved_searches": [],
        "indexing_enabled": False,
        "index_roots": [str(Path.home())],
        "index_exclusions": list(DEFAULT_EXCLUSIONS),
        "network_locations": [],
        "low_space_warn_percent": 10,
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise FilesConfigError(
                f"unreadable files config {cfg_path}: "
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
