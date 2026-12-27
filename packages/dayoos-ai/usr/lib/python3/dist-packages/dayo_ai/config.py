"""Dayo AI configuration (Phase 17).

Settings live in ``~/.config/dayoos-ai/config.json``. Overrides:
``DAYO_AI_HOME`` (directory holding config.json/credentials.json)
and ``DAYO_AI_DATA`` for the data directory. Defaults are
privacy-first: cloud disabled, voice disabled, wake word
unsupported/off, local providers preferred.

API keys are NEVER stored in this file — see credentials.py.
Unknown keys are preserved across load/save round-trips.
"""

import copy
import json
import os
from pathlib import Path

DEFAULT_CONFIG = {
    "default_provider": "ollama",
    "cloud_enabled": False,
    "context_messages": 20,
    "temperature": None,
    "providers": {
        "ollama": {
            "enabled": True,
            "base_url": "http://127.0.0.1:11434",
            "default_model": "",
        },
        "llama_cpp": {
            "enabled": True,
            "base_url": "http://127.0.0.1:8080",
            "default_model": "",
        },
        "openai": {
            "enabled": False,
            "base_url": "https://api.openai.com/v1",
            "default_model": "gpt-4o-mini",
        },
        "openrouter": {
            "enabled": False,
            "base_url": "https://openrouter.ai/api/v1",
            "default_model": "openai/gpt-4o-mini",
        },
        "gemini": {
            "enabled": False,
            "base_url": "https://generativelanguage.googleapis.com/v1beta",
            "default_model": "gemini-2.0-flash",
        },
        "anthropic": {
            "enabled": False,
            "base_url": "https://api.anthropic.com/v1",
            "default_model": "claude-3-5-haiku-latest",
        },
    },
    "voice": {
        "enabled": False,
        "language": "en",
        "stt_model": "",
        "piper_voice": "",
        "microphone": "",
        "speaker": "",
        "wake_word": False,
    },
    "privacy": {
        "retention": "keep_all",
        "max_conversations": 0,
        "attachment_max_bytes": 262144,
        "send_attachments_to_cloud": False,
    },
    "local_models": {
        "models_dir": "",
        "llama_server_port": 8080,
        "llama_ctx": 4096,
        "llama_gpu_layers": 0,
    },
    "ui": {
        "theme": "system",
        "floating_launcher": False,
    },
}


def config_home():
    """Directory holding config.json (and fallback credentials)."""
    override = os.environ.get("DAYO_AI_HOME")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "dayoos-ai"


def data_home():
    """Directory holding conversations, audit log and models."""
    override = os.environ.get("DAYO_AI_DATA")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "dayoos-ai"


def config_path():
    return config_home() / "config.json"


def _deep_merge(base, overlay):
    merged = copy.deepcopy(base)
    for key, value in (overlay or {}).items():
        if (isinstance(value, dict) and isinstance(merged.get(key), dict)):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_config(path=None):
    """Defaults merged under the user's config; never raises."""
    cfg_file = Path(path) if path else config_path()
    try:
        stored = json.loads(cfg_file.read_text())
        if not isinstance(stored, dict):
            stored = {}
    except Exception:  # noqa: BLE001 - missing/corrupt config -> defaults
        stored = {}
    return _deep_merge(DEFAULT_CONFIG, stored)


def save_config(config, path=None):
    """Atomic save (tmp file + rename). Config holds no secrets."""
    cfg_file = Path(path) if path else config_path()
    cfg_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = cfg_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")
    tmp.replace(cfg_file)
    return cfg_file


def default_config():
    return copy.deepcopy(DEFAULT_CONFIG)
