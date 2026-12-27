"""Secure credential storage for Dayo Cloud.

Tokens are account credentials: they go to the system
Secret Service via the `keyring` library when available.
When it is not, tokens are kept **in memory only** for
the current process (session) — this module deliberately
has no plaintext file backend (contrast Phase 17's API-key
store, whose 0600 file fallback is NOT acceptable for
refresh tokens). Passwords are never handled here at all:
authentication happens at the user's configured OIDC
issuer in the browser/system flow (Authorization Code).
"""

import os

SERVICE = "dayo-cloud"

_memory = {}


class CredentialError(Exception):
    pass


def _keyring():
    try:
        import keyring  # noqa: PLC0415
        return keyring
    except Exception:  # noqa: BLE001
        return None


def backend():
    """'secret-service' when keyring works, else 'memory'."""
    kr = _keyring()
    if kr is None:
        return "memory"
    try:
        kr.get_password(SERVICE, "__probe__")
        return "secret-service"
    except Exception:  # noqa: BLE001
        return "memory"


def set_token(name, value):
    if not name or not value:
        raise CredentialError("token name and value required")
    kr = _keyring()
    if kr is not None and backend() == "secret-service":
        kr.set_password(SERVICE, name, value)
        return {"backend": "secret-service", "stored": True}
    _memory[name] = value
    return {"backend": "memory", "stored": True,
            "detail": "Secret Service unavailable — token "
                      "kept in memory only for this session "
                      "(never written to disk in plaintext)"}


def get_token(name):
    kr = _keyring()
    if kr is not None and backend() == "secret-service":
        try:
            return kr.get_password(SERVICE, name)
        except Exception:  # noqa: BLE001
            return None
    return _memory.get(name)


def delete_token(name):
    _memory.pop(name, None)
    kr = _keyring()
    if kr is not None and backend() == "secret-service":
        try:
            kr.delete_password(SERVICE, name)
        except Exception:  # noqa: BLE001
            pass
    return {"deleted": True, "name": name}


def clear_session():
    _memory.clear()
    return {"cleared": True,
            "detail": "in-memory tokens dropped"}


def token_names():
    return sorted(_memory.keys())
