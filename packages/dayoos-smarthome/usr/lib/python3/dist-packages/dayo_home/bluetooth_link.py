"""Bluetooth LE link to Phase 9 devices engine (Phase 22, §7).

Reuses `dayo_devices` (sysfs adapters + bluetoothctl) so
Device Manager and Smart Home Center agree. Active scans
require both our bluetooth toggle AND Phase 9's own
confirmation gate. Arbitrary BLE *device control* is NOT
IMPLEMENTED — manufacturers use undocumented protocols;
Dayo never bypasses device authentication. Paired-device
info comes only from BlueZ as reported by Phase 9.
"""

import shutil

from . import audit, config as _cfg


class BluetoothLinkError(Exception):
    pass


def _devices_engine():
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_devices import engine as devices  # noqa: PLC0415
        return devices
    except Exception as exc:  # noqa: BLE001
        raise BluetoothLinkError(
            f"Phase 9 devices engine unavailable: {exc}"
        ) from exc


def status():
    try:
        engine = _devices_engine()
        info = engine.bluetooth_status()
    except BluetoothLinkError as exc:
        return {"available": False, "detail": str(exc)}
    cfg = _cfg.load_config()
    return {
        "available": bool(info.get("present")),
        "adapters": info.get("adapters_sysfs") or [],
        "powered": info.get("powered"),
        "tool_available": bool(info.get("tool_available")),
        "bluetoothctl_present": shutil.which(
            "bluetoothctl") is not None,
        "scan_enabled_by_user": _cfg.privacy_enabled(
            cfg, "bluetooth_scan"),
        "detail": info.get("note") or (
            "Bluetooth adapter present. BLE scans run only "
            "with your explicit confirmation."),
    }


def paired_devices():
    engine = _devices_engine()
    return engine.bluetooth_devices()


def scan(seconds=10, confirm=False, config=None):
    cfg = config or _cfg.load_config()
    if not _cfg.privacy_enabled(cfg, "bluetooth_scan"):
        raise BluetoothLinkError(
            "BLE scanning disabled — enable Bluetooth in "
            "Smart Home integrations first")
    if not confirm:
        raise BluetoothLinkError(
            "BLE scan requires explicit confirmation")
    engine = _devices_engine()
    found = engine.bluetooth_scan(seconds=seconds,
                                  confirm=True)
    audit.record("bluetooth.scan", f"{seconds}s",
                 found=len(found))
    return found
