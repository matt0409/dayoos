"""Virtualization preferences & storage layout (Phase 29).

XDG config ~/.config/dayoos/virtual.json (env overrides
DAYO_VIRT_HOME/DATA): default network mode, firmware
preference, container runtime preference. VM/container
definitions live under the data home
(~/.local/share/dayoos/virtual). No credentials ever.
"""

import json
import os
from pathlib import Path

CONFIG_NAME = "virtual.json"
VM_FORMAT = "dayo-vm"
VM_FORMAT_VERSION = 1
CONTAINER_SPEC_FORMAT = "dayo-container"
CONTAINER_SPEC_VERSION = 1


class ConfigError(Exception):
    pass


def config_home():
    override = os.environ.get("DAYO_VIRT_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos"


def data_home():
    override = os.environ.get("DAYO_VIRT_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos" / "virtual"


def machines_dir():
    return data_home() / "machines"


def containers_dir():
    return data_home() / "containers"


def images_dir():
    return data_home() / "images"


def disks_dir():
    return data_home() / "disks"


def networks_dir():
    return data_home() / "networks"


def sandboxes_dir():
    return data_home() / "sandboxes"


def config_path():
    return config_home() / CONFIG_NAME


def default_state():
    return {
        "default_firmware": "auto",   # auto|uefi|bios
        "default_network": "nat",     # nat|isolated|bridged|none
        "container_runtime": "auto",  # auto|podman|docker
        "virsh_uri": "qemu:///session",
        "display": "spice",           # spice|vnc|none
    }


def load_state(path=None):
    cfg_path = Path(path) if path else config_path()
    state = default_state()
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text())
        except (OSError, ValueError) as exc:
            raise ConfigError(
                f"unreadable virtualization config "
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
