"""Smart-home credential storage (Phase 22, §10).

Same policy as Phase 21: tokens/passwords live in the
Secret Service (GNOME Keyring / KWallet via `keyring`)
when available, otherwise in process memory only. There
is deliberately NO plaintext file fallback — a Home
Assistant long-lived token or MQTT password must never
sit in a config file, log, or diagnostic export.
"""

SERVICE = "dayo-smarthome"

_memory = {}


def _keyring():
    try:
        import keyring  # noqa: PLC0415
        return keyring
    except Exception:  # noqa: BLE001
        return None


def backend():
    return "secret-service" if _keyring() else "memory"


def set_secret(key, value):
    ring = _keyring()
    if ring is not None:
        ring.set_password(SERVICE, key, value)
        _memory.pop(key, None)
        return "secret-service"
    _memory[key] = value
    return "memory"


def get_secret(key):
    ring = _keyring()
    if ring is not None:
        try:
            value = ring.get_password(SERVICE, key)
        except Exception:  # noqa: BLE001
            value = None
        if value is not None:
            return value
    return _memory.get(key)


def has_secret(key):
    return get_secret(key) is not None


def clear_secret(key):
    ring = _keyring()
    if ring is not None:
        try:
            ring.delete_password(SERVICE, key)
        except Exception:  # noqa: BLE001
            pass
    _memory.pop(key, None)


HA_TOKEN_KEY = "homeassistant.token"
MQTT_PASSWORD_KEY = "mqtt.password"
