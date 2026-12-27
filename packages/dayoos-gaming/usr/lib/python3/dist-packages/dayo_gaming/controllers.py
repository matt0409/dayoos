"""Controller & peripheral inventory for Dayo Gaming (Phase 18).

Detection reads real sysfs: ``/sys/class/input/event*/device``
names + vendor/product ids, ``/dev/input/by-id`` links, and
``/sys/class/power_supply`` battery levels where the kernel
exposes them. Name-based vendor hints are labelled as hints.
Input testing explains what exists (jstest/evtest) — button
presses are never simulated.
"""

import shutil
import subprocess
from pathlib import Path

_NAME_HINTS = (
    ("xbox", "Xbox-style (matched by name)"),
    ("wireless controller", "PlayStation-style (matched by name)"),
    ("dualshock", "PlayStation (DualShock, matched by name)"),
    ("dualsense", "PlayStation (DualSense, matched by name)"),
    ("switch", "Nintendo-style (matched by name)"),
    ("8bitdo", "8BitDo (matched by name)"),
    ("steam controller", "Steam Controller (matched by name)"),
    ("racing", "Racing wheel (matched by name)"),
    ("wheel", "Racing wheel (matched by name)"),
    ("gamepad", "Gamepad (matched by name)"),
    ("controller", "Game controller (matched by name)"),
)

_SKIP_NAMES = ("power button", "sleep button", "lid switch",
               "video bus", "pc speaker", "hda")


def _read(path, default=""):
    try:
        return Path(path).read_text(errors="ignore").strip()
    except OSError:
        return default


def _battery_map(sys_root):
    """power_supply name -> (capacity, status) when exposed."""
    out = {}
    base = Path(sys_root) / "class" / "power_supply"
    if not base.is_dir():
        return out
    for entry in base.iterdir():
        cap = _read(entry / "capacity")
        status = _read(entry / "status")
        if cap:
            out[entry.name] = {"capacity": cap, "status": status,
                               "name": _read(entry / "model_name")
                               or entry.name}
    return out


def _hint(name):
    low = (name or "").lower()
    for hint, label in _NAME_HINTS:
        if hint in low:
            return label
    return ""


def scan_controllers(sys_root="/sys", dev_root="/dev/input",
                     extra_batteries=None):
    """Inventory input devices that look like game controllers."""
    sys_root = Path(sys_root)
    dev_root = Path(dev_root)
    batteries = _battery_map(sys_root)
    if extra_batteries:
        batteries.update(extra_batteries)
    by_id = {}
    byid_dir = dev_root / "by-id"
    if byid_dir.is_dir():
        for link in byid_dir.iterdir():
            try:
                target = link.resolve().name
            except OSError:
                continue
            by_id.setdefault(target, []).append(link.name)
    out = []
    input_base = sys_root / "class" / "input"
    if not input_base.is_dir():
        return out
    for event_dir in sorted(input_base.glob("event*")):
        device = event_dir / "device"
        if not device.is_dir():
            continue
        name = _read(device / "name")
        if not name or name.lower() in _SKIP_NAMES:
            continue
        vendor = _read(device / "id" / "vendor")
        product = _read(device / "id" / "product")
        hint = _hint(name)
        is_controller_like = bool(hint) or vendor not in ("", "0000") \
            and name.lower() not in ("",)
        if not is_controller_like:
            continue
        # Connection kind from sysfs path (usb/bluetooth parent),
        # otherwise honestly unknown.
        devpath = _read(device / "devpath") or str(device)
        kind = "unknown"
        try:
            resolved = str(device.resolve())
        except OSError:
            resolved = devpath
        if "bluetooth" in resolved:
            kind = "bluetooth"
        elif "usb" in resolved:
            kind = "usb"
        battery = None
        for bat_name, bat in batteries.items():
            if bat["name"].lower() in name.lower() or \
                    name.lower() in bat["name"].lower() or \
                    bat_name in "".join(by_id.get(event_dir.name, [])):
                battery = bat
                break
        out.append({
            "name": name,
            "hint": hint,
            "vendor_id": vendor,
            "product_id": product,
            "event_node": f"/dev/input/{event_dir.name}",
            "by_id": by_id.get(event_dir.name, []),
            "connection": kind,
            "battery": battery,
        })
    return out


def tester_status():
    return {
        "jstest": shutil.which("jstest") or "",
        "evtest": shutil.which("evtest") or "",
        "guide": ("Input testing: use `jstest /dev/input/js0` "
                  "(joystick) or `evtest /dev/input/eventN` "
                  "(evdev) when installed (linuxconsole-utils / "
                  "evtest), or the game's own calibration. Dayo "
                  "Gaming lists devices and battery; it does not "
                  "simulate button presses."),
    }


def controller_guidance(controller):
    lines = [
        "Pairing (Bluetooth): enable Bluetooth in Settings, put "
        "the controller in pairing mode, then select it there "
        "(terminal equivalent: `bluetoothctl`).",
        "Xbox controllers over Bluetooth may need the xpadneo "
        "kernel module for full feature support (heavy rumble "
        "Android-style HID quirks); the stock kernel driver "
        "covers basic play. Dayo Gaming does not install kernel "
        "modules automatically.",
        "Wired USB controllers need no pairing — replug and "
        "recheck the device list.",
    ]
    return lines


def controllers_report(sys_root="/sys", dev_root="/dev/input",
                       runner=None):
    controllers = scan_controllers(sys_root, dev_root)
    return {
        "controllers": controllers,
        "count": len(controllers),
        "tester": tester_status(),
        "bluetooth_note": (
            "Bluetooth controllers pair via Settings → Bluetooth "
            "or bluetoothctl; battery shows only when the "
            "kernel exposes it in sysfs."),
        "detail": (f"{len(controllers)} controller-like input "
                   f"device(s) detected" if controllers else
                   "no controllers detected — connect one via "
                   "USB/Bluetooth and it will appear here."),
    }
