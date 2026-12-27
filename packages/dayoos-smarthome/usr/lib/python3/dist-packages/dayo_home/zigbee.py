"""Zigbee support via Zigbee2MQTT (Phase 22, §5).

Detection is honest: USB/serial coordinator *candidates*
are listed with vendor hints (a hint is not proof of a
coordinator), and the Zigbee2MQTT bridge inventory is
parsed from MQTT messages the user feeds us (the bridge
runs its own service — Dayo does not run Zigbee2MQTT).
Pairing is guidance-only: Dayo never enables permit-join
or pairs unknown devices automatically.
"""

import glob
import json
import shutil
from pathlib import Path

# VID:PID -> (hint label). Hints only.
USB_HINTS = {
    "0451:16a2": "Texas Instruments CC2531/CC2652 class "
                "(possible Zigbee coordinator)",
    "10c4:ea60": "Silicon Labs CP2102 USB-UART "
                "(common on coordinator dongles — hint only)",
    "1a86:7523": "WCH CH340 USB-UART (hint only)",
    "0403:6001": "FTDI FT232 USB-UART (hint only)",
}

PAIRING_GUIDANCE = (
    "To add a Zigbee device: open Zigbee2MQTT's own "
    "interface (it is not bundled with Dayo OS), enable "
    "permit-join there yourself, and put the device into "
    "pairing mode per its manual. Dayo Smart Home Center "
    "never enables pairing or joins devices on its own. "
    "Prefer devices with the Zigbee logo and a printed "
    "certificate/QR for Matter-over-Thread where relevant.")


def coordinator_candidates(dev_nodes=None, usb_root=None):
    """List likely coordinator serial devices + USB hints.

    dev_nodes defaults to /dev/ttyUSB* + /dev/ttyACM*;
    usb_root defaults to /sys/bus/usb/devices. Both are
    injectable for tests."""
    sys_usb = Path(usb_root) if usb_root else \
        Path("/sys/bus/usb/devices")
    hints = {}
    if sys_usb.is_dir():
        for entry in sys_usb.iterdir():
            vid_file = entry / "idVendor"
            pid_file = entry / "idProduct"
            if vid_file.is_file() and pid_file.is_file():
                try:
                    vid = vid_file.read_text().strip().lower()
                    pid = pid_file.read_text().strip().lower()
                except OSError:
                    continue
                key = f"{vid}:{pid}"
                if key in USB_HINTS:
                    hints[key] = {
                        "hint": USB_HINTS[key],
                        "sysfs": entry.name}
    nodes = list(dev_nodes) if dev_nodes is not None else (
        sorted(glob.glob("/dev/ttyUSB*"))
        + sorted(glob.glob("/dev/ttyACM*")))
    return {
        "serial_candidates": [str(n) for n in nodes],
        "usb_hints": hints,
        "lsusb_available": shutil.which("lsusb") is not None,
        "detail": ("USB hints are hints, not proof of a "
                   "Zigbee coordinator. Zigbee support is "
                   "claimed only after a compatible "
                   "coordinator + device are tested."
                   if not hints else
                   "possible coordinator hardware nearby "
                   "(hint-level; still untested with a real "
                   "device)"),
    }


def parse_bridge_devices(payload, prefix="zigbee2mqtt"):
    """Parse zigbee2mqtt/bridge/devices payload -> records."""
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return []
    if isinstance(data, dict):
        data = data.get("devices") or []
    if not isinstance(data, list):
        return []
    records = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        records.append({
            "ieee_address": entry.get("ieee_address"),
            "network_address": entry.get("network_address"),
            "friendly_name": entry.get("friendly_name")
            or entry.get("ieee_address"),
            "model_id": entry.get("model_id"),
            "definition": entry.get("definition"),
            "vendor": (entry.get("definition") or {}).get(
                "vendor"),
            "source": "zigbee2mqtt",
            "availability_topic": (
                f"{prefix}/{entry.get('friendly_name')}"
                f"/availability"),
        })
    return records


def parse_availability(topic, payload, prefix="zigbee2mqtt"):
    """<prefix>/<name>/availability -> (name, online bool)."""
    parts = str(topic).split("/")
    if len(parts) != 3 or parts[0] != prefix \
            or parts[2] != "availability":
        return None
    try:
        text = payload.decode() if isinstance(
            payload, (bytes, bytearray)) else str(payload)
    except Exception:  # noqa: BLE001
        return None
    return parts[1], text.strip().lower() == "online"


def status(config=None, messages=None):
    """messages: optional iterable of (topic, payload) already
    received from the configured MQTT subscription feed —
    Dayo parses what it actually received, nothing more."""
    from . import config as _cfg
    cfg = config or _cfg.load_config()
    prefix = (cfg.get("zigbee") or {}).get(
        "bridge_prefix", "zigbee2mqtt")
    devices = []
    availability = {}
    for topic, payload in messages or []:
        if topic == f"{prefix}/bridge/devices":
            devices = parse_bridge_devices(payload, prefix)
        parsed = parse_availability(topic, payload, prefix)
        if parsed:
            availability[parsed[0]] = parsed[1]
    return {
        "enabled": _cfg.privacy_enabled(cfg, "zigbee"),
        "coordinator": coordinator_candidates(),
        "bridge_devices_seen": len(devices),
        "devices": devices,
        "availability": availability,
        "pairing_guidance": PAIRING_GUIDANCE,
        "detail": ("Zigbee2MQTT runs as its own service "
                   "(not bundled). Dayo reads its MQTT "
                   "bridge topics when you feed them; no "
                   "device is paired automatically."
                   if not devices else
                   "bridge devices below come from real "
                   "Zigbee2MQTT messages you received"),
    }
