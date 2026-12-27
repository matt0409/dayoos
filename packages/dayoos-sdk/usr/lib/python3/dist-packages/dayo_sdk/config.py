"""Dayo SDK paths and template resolution.

Resolution order for templates and docs payloads:
1. DAYO_SDK_TEMPLATES / DAYO_SDK_DOCS env overrides
2. installed payload under /usr/share/dayoos/sdk/
3. repository checkout layout (packages/dayoos-sdk/usr/...)
   — used by the test suite and developers without install.
"""

import os
from pathlib import Path


class SdkError(Exception):
    pass


def _repo_payload_root():
    here = Path(__file__).resolve()
    # .../usr/lib/python3/dist-packages/dayo_sdk/config.py
    # ->     .../usr/share/dayoos/sdk
    parts = here.parents
    for parent in parts:
        candidate = parent / "share" / "dayoos" / "sdk"
        if candidate.is_dir():
            return candidate
    return None


def templates_dir():
    override = os.environ.get("DAYO_SDK_TEMPLATES")
    if override:
        return Path(override)
    installed = Path("/usr/share/dayoos/sdk/templates")
    if installed.is_dir():
        return installed
    repo = _repo_payload_root()
    if repo is not None:
        return repo / "templates"
    return installed  # reported honestly by callers


def docs_dir():
    override = os.environ.get("DAYO_SDK_DOCS")
    if override:
        return Path(override)
    installed = Path("/usr/share/doc/dayoos-sdk")
    if installed.is_dir():
        return installed
    repo = _repo_payload_root()
    if repo is not None:
        return repo.parent.parent / "doc" / "dayoos-sdk"
    return installed


def sdk_data_home():
    override = os.environ.get("DAYO_SDK_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "sdk"


def sdk_config_home():
    override = os.environ.get("DAYO_SDK_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def atomic_write_json(path, data):
    import json
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)
