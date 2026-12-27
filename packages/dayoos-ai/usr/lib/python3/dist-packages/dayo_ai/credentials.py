"""Secure API-key storage for Dayo AI (Phase 17).

Preferred backend: the system Secret Service via the ``keyring``
library (GNOME Keyring / KWallet on a real desktop). Fallback:
a JSON file with mode 0600 inside a 0700 directory under the
config home — clearly reported so the user knows which backend
holds their keys. Keys are never logged, never printed, and
never stored in config.json or the repository.
"""

import json
import os
from pathlib import Path

from . import config as _cfg

SERVICE = "dayoos-ai"


class CredentialStore:
    def __init__(self, path=None, backend=None):
        """backend: None (auto) | 'keyring' | 'file'."""
        self._path = Path(path) if path else (
            Path(os.environ["DAYO_AI_CREDENTIALS"])
            if os.environ.get("DAYO_AI_CREDENTIALS")
            else _cfg.config_home() / "credentials.json")
        self._keyring = None
        self.backend = "file"
        if backend != "file":
            try:
                import keyring  # type: ignore
                # Probe: a null/fail backend raises or behaves oddly;
                # a real Secret Service answers cleanly.
                keyring.get_password(SERVICE, "__dayo_probe__")
                info = keyring.get_keyring()
                name = type(info).__name__.lower()
                if "null" in name or "fail" in name:
                    raise RuntimeError("no usable keyring backend")
                self._keyring = keyring
                self.backend = "secret-service"
            except Exception:  # noqa: BLE001 - fall back to file store
                self._keyring = None
                self.backend = "file"
        if backend == "keyring" and self._keyring is None:
            raise RuntimeError(
                "Secret Service (keyring) backend unavailable; "
                "install python3-keyring with a running keyring")

    # -- file backend ------------------------------------------------- #
    def _load_file(self):
        try:
            data = json.loads(self._path.read_text())
            if isinstance(data, dict) and isinstance(
                    data.get("providers"), dict):
                return data["providers"]
        except Exception:  # noqa: BLE001
            pass
        return {}

    def _save_file(self, providers):
        self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(self._path.parent, 0o700)
        except OSError:
            pass
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(
            {"version": 1, "providers": providers}, indent=2) + "\n")
        os.chmod(tmp, 0o600)
        tmp.replace(self._path)
        try:
            os.chmod(self._path, 0o600)
        except OSError:
            pass

    # -- public API ---------------------------------------------------- #
    def get(self, provider_id):
        if self._keyring is not None:
            try:
                return self._keyring.get_password(SERVICE, provider_id)
            except Exception:  # noqa: BLE001
                return None
        value = self._load_file().get(provider_id)
        return value or None

    def set(self, provider_id, key):
        if not provider_id or not isinstance(key, str) or not key.strip():
            raise ValueError("provider id and a non-empty key are required")
        key = key.strip()
        if self._keyring is not None:
            self._keyring.set_password(SERVICE, provider_id, key)
            return
        providers = self._load_file()
        providers[provider_id] = key
        self._save_file(providers)

    def delete(self, provider_id):
        if self._keyring is not None:
            try:
                self._keyring.delete_password(SERVICE, provider_id)
            except Exception:  # noqa: BLE001 - already absent
                pass
            return self.get(provider_id) is None
        providers = self._load_file()
        existed = providers.pop(provider_id, None) is not None
        if existed:
            self._save_file(providers)
        return existed

    def has(self, provider_id):
        return bool(self.get(provider_id))

    def __repr__(self):
        # Deliberately reveals nothing about stored values.
        return f"<CredentialStore backend={self.backend} path={self._path}>"
