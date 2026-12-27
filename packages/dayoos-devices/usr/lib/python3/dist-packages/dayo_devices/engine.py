"""Dayo Device Manager engine (Phase 9).

Hardware detection is sysfs/proc-first so it works on a stock install
with or without pciutils/usbutils, and is enriched by real tools when
present (nmcli, wpctl/pactl, bluetoothctl, smartctl, glxinfo, lsblk,
lpstat, scanimage). Nothing here invents hardware: absent sources are
reported as absent. Read-only detection never needs root. Mutations
(driver install/remove via the App Center transaction engine, Bluetooth
power, audio defaults/volume, mic/output tests) require explicit
confirmation; driver package operations additionally require
administrator privileges (the App Center engine enforces both).

Compatibility statuses (never assigned from manufacturer/model alone):
  Fully Supported / Supported / Partially Supported / Experimental /
  Unsupported / Not Tested
recorded in the compatibility database only with evidence, or inferred
conservatively from live detection (driver bound -> Supported,
no driver bound -> Unsupported, otherwise Not Tested).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

STATUS_FULLY = "Fully Supported"
STATUS_SUPPORTED = "Supported"
STATUS_PARTIAL = "Partially Supported"
STATUS_EXPERIMENTAL = "Experimental"
STATUS_UNSUPPORTED = "Unsupported"
STATUS_NOT_TESTED = "Not Tested"
ALL_STATUSES = (STATUS_FULLY, STATUS_SUPPORTED, STATUS_PARTIAL,
                STATUS_EXPERIMENTAL, STATUS_UNSUPPORTED, STATUS_NOT_TESTED)


class DeviceError(Exception):
    """Refusal or detection failure with a user-actionable message."""


class ConfirmationRequired(DeviceError):
    pass


# --------------------------------------------------------------------------- #
# Roots (overridable for tests / alternate environments)
# --------------------------------------------------------------------------- #
def sysfs_root():
    return Path(os.environ.get("DAYO_SYSFS", "/sys"))


def proc_root():
    return Path(os.environ.get("DAYO_PROC", "/proc"))


def dev_root():
    return Path(os.environ.get("DAYO_DEV", "/dev"))


def _read(path, default=None):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def _run(args, timeout=60):
    proc = subprocess.run([str(a) for a in args], capture_output=True,
                          text=True, timeout=timeout)
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _which(tool):
    return shutil.which(tool)


def _require_admin(what):
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise DeviceError(
            f"{what} needs administrator privileges. Re-run via pkexec, e.g. "
            f"pkexec dayo-devices {what.split()[0]} ...")


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"Confirmation required for: {what}. Nothing was changed.")


def kernel_release():
    return _read(proc_root() / "sys" / "kernel" / "osrelease", "unknown")


# --------------------------------------------------------------------------- #
# Vendor / class tables (identification only — never used as compatibility)
# --------------------------------------------------------------------------- #
PCI_VENDORS = {
    0x10de: "NVIDIA", 0x1002: "AMD", 0x1022: "AMD", 0x8086: "Intel",
    0x14e4: "Broadcom", 0x168c: "Qualcomm Atheros", 0x14c3: "MediaTek",
    0x10ec: "Realtek", 0x1b21: "ASMedia", 0x144d: "Samsung",
    0x15b3: "NVIDIA Networking (Mellanox)", 0x8087: "Intel",
    0x1a3b: "Aquantia", 0x12d1: "Huawei", 0x2e00: "VirtualBox",
    0x1af4: "Red Hat (virtio)", 0x1b36: "Red Hat QEMU",
}
USB_VENDORS = {
    0x1d6b: "Linux Foundation (hub)", 0x046d: "Logitech",
    0x045e: "Microsoft", 0x05ac: "Apple", 0x18d1: "Google",
    0x0bda: "Realtek", 0x093a: "PixArt Imaging", 0x04f2: "Chicony",
    0x0c45: "Microdia", 0x8087: "Intel", 0x05e3: "Genesys Logic",
    0x2109: "VIA Labs hub", 0x0b95: "ASIX", 0x2357: "TP-Link",
    0x04ca: "Lite-On", 0x0489: "Qualcomm Atheros (USB)",
}

CLASS_CATEGORIES = {
    0x01: "Storage controller", 0x02: "Network controller",
    0x03: "Display controller", 0x04: "Multimedia",
    0x05: "Memory controller", 0x06: "Bridge", 0x07: "Communication",
    0x08: "System peripheral", 0x09: "Input device",
    0x0B: "Processor", 0x0C: "Serial bus", 0x0D: "Wireless controller",
    0x0F: "Encryption controller", 0x10: "Signal processing",
    0x12: "Instrumentation",
}


def _pci_vendor_name(vid):
    return PCI_VENDORS.get(vid, f"Unknown vendor (0x{vid:04x})")


def _usb_vendor_name(vid):
    return USB_VENDORS.get(vid, f"Unknown vendor (0x{vid:04x})")


def _class_category(code):
    base = code >> 8
    return CLASS_CATEGORIES.get(base, f"Other (class 0x{code:04x})")


# --------------------------------------------------------------------------- #
# PCI devices (sysfs) + lspci enrichment
# --------------------------------------------------------------------------- #
def pci_devices():
    dev_dir = sysfs_root() / "bus" / "pci" / "devices"
    devices = []
    if not dev_dir.is_dir():
        return devices
    for entry in sorted(dev_dir.iterdir()):
        vendor = _read(entry / "vendor")
        device = _read(entry / "device")
        klass = _read(entry / "class")
        if not vendor or not device or not klass:
            continue
        try:
            vid = int(vendor, 16)
            did = int(device, 16)
            full = int(klass, 16)
        except ValueError:
            continue
        # sysfs class value is 0xBBSSPP (base, sub, prog-if).
        base = (full >> 16) & 0xFF
        sub = (full >> 8) & 0xFF
        driver_link = entry / "driver"
        driver = None
        if driver_link.is_symlink():
            driver = driver_link.resolve().name
        devices.append({
            "slot": entry.name,
            "vendor_id": f"{vid:04x}", "device_id": f"{did:04x}",
            "pci_id": f"{vid:04x}:{did:04x}",
            "vendor": _pci_vendor_name(vid),
            "device_name": _lspci_name(entry.name),
            "class_code": f"0x{full:06x}",
            "category": CLASS_CATEGORIES.get(base, f"Other (0x{base:02x})"),
            "subclass": sub,
            "driver": driver,
            "subsystem_vendor": _read(entry / "subsystem_vendor"),
            "subsystem_device": _read(entry / "subsystem_device"),
        })
    return devices


_LSPCI_CACHE = None


def _lspci_name(slot):
    global _LSPCI_CACHE
    if _LSPCI_CACHE is None:
        _LSPCI_CACHE = {}
        if _which("lspci"):
            try:
                rc, out, _ = _run(["lspci", "-nn"], timeout=60)
                if rc == 0:
                    for line in out.splitlines():
                        if " " in line:
                            s, rest = line.split(None, 1)
                            name = re.sub(r"\s*\[[0-9a-f]{4}:[0-9a-f]{4}\]\s*$",
                                          "", rest).strip()
                            _LSPCI_CACHE[s] = name
            except (OSError, subprocess.SubprocessError):
                pass
    return _LSPCI_CACHE.get(slot)


# --------------------------------------------------------------------------- #
# Compatibility database (shipped seed + user-recorded evidence)
# --------------------------------------------------------------------------- #
def _shipped_db_path():
    env = os.environ.get("DAYO_DEVICES_COMPAT_DB")
    if env:
        return Path(env)
    installed = Path("/usr/share/dayoos/devices/compatibility.json")
    if installed.is_file():
        return installed
    for parent in Path(__file__).resolve().parents:
        cand = parent / "usr" / "share" / "dayoos" / "devices" / "compatibility.json"
        if cand.is_file():
            return cand
    return installed


def _user_db_path():
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "dayoos" / "devices" / "compatibility.json"


def _load_db(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data.get("entries", []) if isinstance(data, dict) else []
    except (OSError, ValueError):
        return []


def compatibility_entries():
    """Shipped entries overlaid by user-recorded evidence (user wins)."""
    merged = {}
    for entry in _load_db(_shipped_db_path()) + _load_db(_user_db_path()):
        key = entry.get("match", {}).get("pci") or entry.get("match", {}).get("usb")
        if key:
            merged[key] = entry
    return list(merged.values())


def compat_lookup(kind, ident):
    for entry in compatibility_entries():
        if entry.get("match", {}).get(kind) == ident:
            return entry
    return None


def compat_status(kind, ident, driver):
    """Evidence-based status: DB record first, then conservative live
    inference. Fully Supported requires a DB record with evidence."""
    entry = compat_lookup(kind, ident)
    if entry:
        return {
            "status": entry.get("status", STATUS_NOT_TESTED),
            "evidence": entry.get("evidence", ""),
            "source": "compatibility database",
            "date": entry.get("date"),
        }
    if driver:
        return {
            "status": STATUS_SUPPORTED,
            "evidence": f"Kernel driver '{driver}' is bound (live detection).",
            "source": "live detection",
            "date": None,
        }
    return {
        "status": STATUS_NOT_TESTED,
        "evidence": "No driver bound and no recorded test evidence.",
        "source": "live detection",
        "date": None,
    }


def record_compat(kind, ident, status, evidence, notes=""):
    if kind not in ("pci", "usb"):
        raise DeviceError("match kind must be 'pci' or 'usb'.")
    if status not in ALL_STATUSES:
        raise DeviceError(f"status must be one of {ALL_STATUSES}.")
    if not evidence or not evidence.strip():
        raise DeviceError(
            "Evidence is required: statuses are recorded from detection or "
            "testing evidence, never from manufacturer/model alone.")
    if status == STATUS_FULLY and len(evidence.strip()) < 20:
        raise DeviceError(
            "Fully Supported requires substantive evidence (what was "
            "tested, where, and how).")
    if not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", ident or ""):
        raise DeviceError(f"Invalid {kind} id {ident!r}; expected 'vvvv:dddd'.")
    path = _user_db_path()
    entries = _load_db(path)
    entries = [e for e in entries
               if not (e.get("match", {}).get(kind) == ident)]
    import datetime as _dt
    entries.append({
        "match": {kind: ident},
        "status": status,
        "evidence": evidence.strip(),
        "notes": notes.strip(),
        "date": _dt.date.today().isoformat(),
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": 1, "entries": entries}, indent=2))
    tmp.replace(path)
    return {"recorded": ident, "status": status, "file": str(path)}


# --------------------------------------------------------------------------- #
# Graphics
# --------------------------------------------------------------------------- #
def _gpu_vendor(vid_hex):
    vid = int(vid_hex, 16)
    if vid == 0x10DE:
        return "nvidia"
    if vid in (0x1002, 0x1022):
        return "amd"
    if vid == 0x8086:
        return "intel"
    return "other"


def gpus():
    result = []
    for dev in pci_devices():
        if dev["category"] != "Display controller":
            continue
        vendor_kind = _gpu_vendor(dev["vendor_id"])
        compat = compat_status("pci", dev["pci_id"], dev["driver"])
        result.append({
            **dev,
            "gpu_vendor": vendor_kind,
            "active_driver": dev["driver"],
            "compatibility": compat["status"],
            "compatibility_evidence": compat["evidence"],
            "renderers": _glxinfo_renderer(),
            "outputs": _drm_outputs(),
        })
    return result


def _glxinfo_renderer():
    if not _which("glxinfo"):
        return None
    try:
        rc, out, _ = _run(["glxinfo", "-B"], timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if rc != 0:
        return None
    info = {}
    for line in out.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            info[key.strip()] = value.strip()
    renderer = info.get("OpenGL renderer string")
    if renderer:
        return {"renderer": renderer,
                "vendor": info.get("OpenGL vendor string"),
                "version": info.get("OpenGL version")}
    return None


def _drm_outputs():
    outputs = []
    drm = sysfs_root() / "class" / "drm"
    if not drm.is_dir():
        return outputs
    for entry in sorted(drm.iterdir()):
        if "-" not in entry.name or entry.name.startswith("render"):
            continue
        status = _read(entry / "status")
        modes = (_read(entry / "modes") or "").splitlines()
        outputs.append({
            "connector": entry.name,
            "status": status,
            "connected": status == "connected",
            "modes": modes[:20],
            "current_mode": modes[0] if modes and status == "connected" else None,
        })
    return outputs


def _dpkg_installed(patterns):
    if not _which("dpkg-query"):
        return {}
    rc, out, _ = _run(["dpkg-query", "-W", "-f=${Package}\\t${Status}\\t${Version}\\n"],
                      timeout=60)
    if rc != 0:
        return {}
    result = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and "install ok installed" in parts[1]:
            if any(re.match(p, parts[0]) for p in patterns):
                result[parts[0]] = parts[2]
    return result


def nvidia_driver_options():
    """Distribution-archive NVIDIA driver options + what's installed.
    Detection only — installation is a separate confirmed action."""
    gpus_nv = [g for g in gpus() if g["gpu_vendor"] == "nvidia"]
    if not gpus_nv:
        return {"present": False, "gpus": [], "options": [],
                "note": "No NVIDIA GPU detected."}
    installed = _dpkg_installed([r"nvidia-driver.*", r"nvidia-dkms",
                                 r"libnvidia.*", r"xserver-xorg-video-nvidia.*"])
    options = []
    if _which("apt-cache"):
        try:
            rc, out, _ = _run(["apt-cache", "search", "--names-only",
                               r"^nvidia-driver-[0-9]+$"], timeout=120)
            names = [l.strip() for l in out.splitlines() if l.strip()] if rc == 0 else []
            rc2, out2, _ = _run(["apt-cache", "search", "--names-only",
                                 "^nvidia-driver$"], timeout=120)
            if rc2 == 0:
                names += [l.strip() for l in out2.splitlines() if l.strip()]
        except (OSError, subprocess.SubprocessError):
            names = []
        for name in sorted(set(names)):
            candidate = None
            try:
                rc3, out3, _ = _run(["apt-cache", "policy", name], timeout=60)
                m = re.search(r"Candidate:\s*(\S+)", out3)
                candidate = m.group(1) if m else None
            except (OSError, subprocess.SubprocessError):
                pass
            options.append({"package": name, "candidate": candidate,
                            "installed_version": installed.get(name)})
    active = gpus_nv[0]["active_driver"]
    return {
        "present": True,
        "gpus": [{"slot": g["slot"], "pci_id": g["pci_id"],
                  "active_driver": g["active_driver"]} for g in gpus_nv],
        "active_driver": active,
        "driver_kind": ("proprietary (nvidia)" if active == "nvidia"
                        else "open-source (nouveau)" if active == "nouveau"
                        else f"unknown/none ({active})"),
        "installed_packages": installed,
        "options": options,
    }


def graphics_recovery_instructions():
    """Static, honest recovery procedure. Returned as text for display;
    nothing here is executed automatically."""
    return (
        "If a graphics driver change leaves you with a black screen:\n"
        "1. At the GRUB boot menu, press `e` and add `nomodeset` to the "
        "linux line, then boot with Ctrl+X. This loads a basic display "
        "driver for this session only.\n"
        "2. Log in, open Dayo Device Manager → Driver Center, and remove "
        "the proprietary driver packages (or reinstall the previously "
        "working ones), then reboot normally.\n"
        "3. If you cannot reach a graphical login, switch to a text "
        "console (Ctrl+Alt+F3), log in, and remove the packages with:\n"
        "     sudo apt-get remove --purge 'nvidia-*'   (adjust to the "
        "packages shown in the Driver Center)\n"
        "     sudo dkms autoinstall\n"
        "   then `sudo reboot`.\n"
        "4. AMD/Intel systems use in-kernel drivers (amdgpu/i915) plus "
        "Mesa from the archive; there is no proprietary kernel module to "
        "remove — update Mesa via the App Center instead.\n"
        "Dayo never installs a graphics driver without your confirmation, "
        "and never installs Windows drivers into the Linux kernel.\n"
    )


# --------------------------------------------------------------------------- #
# CPU / memory / modules
# --------------------------------------------------------------------------- #
def cpu_info():
    info = {"kernel": kernel_release()}
    text = _read(proc_root() / "cpuinfo", "") or ""
    model = None
    processors = 0
    cores = None
    for line in text.splitlines():
        if line.startswith("processor"):
            processors += 1
        elif line.startswith("model name") and model is None:
            model = line.split(":", 1)[1].strip()
        elif line.startswith("cpu cores") and cores is None:
            try:
                cores = int(line.split(":", 1)[1].strip())
            except ValueError:
                pass
    info.update({"model": model, "logical_cpus": processors, "cores": cores})
    if _which("lscpu"):
        try:
            rc, out, _ = _run(["lscpu", "-J"], timeout=30)
            if rc == 0:
                fields = {e.get("field", "").rstrip(":").lower(): e.get("data")
                          for e in json.loads(out).get("lscpu", [])}
                info["lscpu"] = fields
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return info


def memory_info():
    info = {}
    parsed = {}
    for line in (_read(proc_root() / "meminfo", "") or "").splitlines():
        m = re.match(r"(\w+):\s+(\d+)\s*kB", line)
        if m:
            parsed[m.group(1)] = int(m.group(2)) * 1024
    info["total_bytes"] = parsed.get("MemTotal")
    info["available_bytes"] = parsed.get("MemAvailable")
    info["swap_total_bytes"] = parsed.get("SwapTotal")
    info["swap_free_bytes"] = parsed.get("SwapFree")
    return info


def kernel_modules():
    modules = []
    for line in (_read(proc_root() / "modules", "") or "").splitlines():
        parts = line.split()
        if parts:
            try:
                used = int(parts[2]) if len(parts) > 2 else None
            except ValueError:
                used = None
            modules.append({"name": parts[0], "used_by_count": used})
    return modules


# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #
def _mounts():
    mounts = {}
    for line in (_read(proc_root() / "mounts", "") or "").splitlines():
        parts = line.split()
        if len(parts) >= 3:
            mounts.setdefault(parts[0], []).append(
                {"mountpoint": parts[1], "fstype": parts[2]})
    return mounts


def _lsblk_info():
    if not _which("lsblk"):
        return {}
    try:
        rc, out, _ = _run(["lsblk", "-J", "-o",
                           "NAME,SIZE,TYPE,MODEL,VENDOR,SERIAL,TRAN,RM,MOUNTPOINTS,ROTA"],
                          timeout=60)
        if rc != 0:
            return {}
        result = {}

        def walk(nodes):
            for node in nodes or []:
                name = node.get("name")
                if name:
                    result[name] = node
                walk(node.get("children"))
        walk(json.loads(out).get("blockdevices"))
        return result
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def storage_devices():
    block_dir = sysfs_root() / "block"
    devices = []
    if not block_dir.is_dir():
        return devices
    mounts = _mounts()
    lsblk = _lsblk_info()
    for entry in sorted(block_dir.iterdir()):
        name = entry.name
        if name.startswith(("loop", "ram")):
            continue
        size_sectors = _read(entry / "size")
        try:
            lsize = int(_read(entry / "queue" / "logical_block_size", "512"))
        except ValueError:
            lsize = 512
        try:
            size_bytes = int(size_sectors) * lsize if size_sectors else None
        except ValueError:
            size_bytes = None
        dev_path = str(dev_root() / name)
        lsblk_row = lsblk.get(name, {})
        mounted = mounts.get(dev_path, [])
        # Whole-disk partitions appear as /dev/sda1 etc.; count mounts of
        # this disk or its partitions.
        part_mounts = [m for src, ms in mounts.items()
                       if src == dev_path or src.startswith(dev_path)
                       for m in ms]
        devices.append({
            "name": name,
            "device": dev_path,
            "model": _read(entry / "device" / "model") or lsblk_row.get("model"),
            "vendor": _read(entry / "device" / "vendor") or lsblk_row.get("vendor"),
            "serial": _read(entry / "device" / "serial") or lsblk_row.get("serial"),
            "size_bytes": size_bytes,
            "transport": lsblk_row.get("tran") or _transport_hint(entry),
            "removable": (_read(entry / "removable") == "1"
                          or lsblk_row.get("rm") in (True, "1")),
            "rotational": _read(entry / "queue" / "rotational"),
            "mounted": part_mounts,
            "smart": smart_health(dev_path),
        })
    return devices


def _transport_hint(entry):
    dev = entry / "device"
    try:
        resolved = str(dev.resolve())
    except OSError:
        return None
    if "/nvme" in resolved or dev.joinpath("nvme1n1").exists():
        return "nvme"
    return None


def smart_health(device_path):
    """SMART summary when smartctl exists; notes permission limits.
    Read-only; some devices require root for SMART access."""
    if not _which("smartctl"):
        return {"available": False, "reason": "smartctl not installed "
                "(package: smartmontools)."}
    try:
        rc, out, err = _run(["smartctl", "-H", "-A", "-j", device_path],
                            timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "reason": f"smartctl failed to run: {exc}"}
    try:
        data = json.loads(out)
    except ValueError:
        return {"available": False,
                "reason": (err or out or "smartctl returned no JSON")[-300:]}
    status = (data.get("smart_status") or {}).get("result")
    result = {"available": True, "overall_status": status, "device": device_path}
    nvme = data.get("nvme_smart_health_information_log") or {}
    if nvme:
        result["temperature_c"] = nvme.get("temperature")
        result["power_on_hours"] = nvme.get("power_on_hours")
        result["percentage_used"] = nvme.get("percentage_used")
    attrs = ((data.get("ata_smart_attributes") or {}).get("table")) or []
    temp = None
    hours = None
    for attr in attrs:
        if attr.get("name") == "Temperature_Celsius":
            temp = (attr.get("raw") or {}).get("value")
        if attr.get("id") == 9:
            hours = (attr.get("raw") or {}).get("value")
    if temp is not None:
        result["temperature_c"] = temp
    if hours is not None:
        result["power_on_hours"] = hours
    if "messages" in data and status is None:
        result["messages"] = data["messages"][:3]
    return result


# --------------------------------------------------------------------------- #
# Network / Wi-Fi
# --------------------------------------------------------------------------- #
def _nmcli_devices():
    if not _which("nmcli"):
        return {}
    try:
        rc, out, _ = _run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION",
                           "device", "status"], timeout=60)
    except (OSError, subprocess.SubprocessError):
        return {}
    if rc != 0:
        return {}
    result = {}
    for line in out.splitlines():
        parts = line.split(":")
        if len(parts) >= 4:
            result[parts[0]] = {"type": parts[1], "state": parts[2],
                                "connection": ":".join(parts[3:]) or None}
    return result


def network_interfaces():
    net_dir = sysfs_root() / "class" / "net"
    interfaces = []
    if not net_dir.is_dir():
        return interfaces
    nmcli = _nmcli_devices()
    for entry in sorted(net_dir.iterdir()):
        driver = None
        link = entry / "device" / "driver"
        if link.is_symlink():
            driver = link.resolve().name
        is_wireless = (entry / "phy80211").exists() or (entry / "wireless").exists()
        speed = _read(entry / "speed")
        try:
            speed_mbps = int(speed) if speed and int(speed) > 0 else None
        except ValueError:
            speed_mbps = None
        nm = nmcli.get(entry.name, {})
        interfaces.append({
            "name": entry.name,
            "driver": driver,
            "mac": _read(entry / "address"),
            "operstate": _read(entry / "operstate"),
            "mtu": _read(entry / "mtu"),
            "speed_mbps": speed_mbps,
            "kind": "wireless" if is_wireless else "wired",
            "nmcli_type": nm.get("type"),
            "nmcli_state": nm.get("state"),
            "connection": nm.get("connection"),
        })
    return interfaces


def wifi_status():
    status = {"available": False}
    if _which("nmcli"):
        try:
            rc, out, _ = _run(["nmcli", "radio", "wifi"], timeout=30)
            if rc == 0:
                status.update({"available": True,
                               "radio": out.strip().lower() or None,
                               "via": "NetworkManager (nmcli)"})
        except (OSError, subprocess.SubprocessError):
            pass
    if _which("rfkill"):
        try:
            rc, out, _ = _run(["rfkill", "list", "wifi"], timeout=30)
            status["rfkill"] = out.strip()[-500:] if rc == 0 else None
        except (OSError, subprocess.SubprocessError):
            pass
    nets = [i for i in network_interfaces() if i["kind"] == "wireless"]
    status["adapters"] = nets
    return status


def missing_firmware_candidates():
    """PCI network/display/multimedia devices with no driver bound are
    the classic missing-firmware/driver signal. Detection only."""
    candidates = []
    for dev in pci_devices():
        if dev["driver"]:
            continue
        cat = dev["category"]
        if cat in ("Network controller", "Display controller", "Multimedia"):
            candidates.append({
                "slot": dev["slot"], "pci_id": dev["pci_id"],
                "vendor": dev["vendor"], "device_name": dev["device_name"],
                "category": cat,
                "hint": ("No kernel driver is bound. Check for matching "
                         "firmware packages (firmware-*) or a Driver "
                         "Center package; see `journalctl -b -p err` "
                         "and `dmesg | grep -i firmware` for the exact "
                         "missing file (root may be required to read "
                         "the kernel log)."),
            })
    return candidates


# --------------------------------------------------------------------------- #
# Bluetooth
# --------------------------------------------------------------------------- #
def _bluetoothctl_show():
    if not _which("bluetoothctl"):
        return None
    try:
        rc, out, _ = _run(["bluetoothctl", "show"], timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if rc != 0:
        return None
    info = {}
    for line in out.splitlines():
        m = re.match(r"\s*(Controller|Powered|Discoverable|Discovering|"
                     r"Modalias|Name|Address)\s*:\s*(.*)", line)
        if m:
            info[m.group(1).lower()] = m.group(2).strip()
    return info or None


def bluetooth_status():
    sys_bt = sysfs_root() / "class" / "bluetooth"
    adapters = []
    if sys_bt.is_dir():
        adapters = sorted(p.name for p in sys_bt.iterdir())
    show = _bluetoothctl_show()
    return {
        "adapters_sysfs": adapters,
        "present": bool(adapters or show),
        "controller": show,
        "tool_available": bool(_which("bluetoothctl")),
        "powered": (show.get("powered") if show else None),
        "service": "bluetoothd (BlueZ)",
        "note": (None if adapters or show else
                 "No Bluetooth adapter detected in sysfs; bluetoothctl "
                 "is unavailable or reports no controller."),
    }


def bluetooth_devices():
    if not _which("bluetoothctl"):
        raise DeviceError("bluetoothctl not installed (package: bluez).")
    try:
        rc, out, err = _run(["bluetoothctl", "devices"], timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise DeviceError(f"bluetoothctl failed: {exc}") from exc
    if rc != 0:
        raise DeviceError(f"bluetoothctl devices failed: {(err or out)[-300:]}")
    devices = []
    for line in out.splitlines():
        m = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s+(.*)", line)
        if m:
            devices.append({"address": m.group(1), "name": m.group(2).strip()})
    return devices


def bluetooth_power(on, confirm=False):
    _require_confirm(confirm, f"turning Bluetooth {'on' if on else 'off'}")
    if not _which("bluetoothctl"):
        raise DeviceError("bluetoothctl not installed (package: bluez).")
    rc, out, err = _run(["bluetoothctl", "power", "on" if on else "off"],
                        timeout=60)
    if rc != 0 or "failed" in (out + err).lower():
        raise DeviceError(
            f"bluetoothctl power {'on' if on else 'off'} failed: "
            f"{(err or out)[-300:]} (administrator rights may be required)")
    return {"powered": bool(on), "output": (out + err).strip()[-300:]}


def bluetooth_scan(seconds=10, confirm=False):
    _require_confirm(confirm, "scanning for Bluetooth devices")
    if not _which("bluetoothctl"):
        raise DeviceError("bluetoothctl not installed (package: bluez).")
    if not (3 <= int(seconds) <= 60):
        raise DeviceError("scan duration must be 3-60 seconds.")
    proc = subprocess.Popen(
        ["bluetoothctl", "--timeout", str(int(seconds)), "scan", "on"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        out, _ = proc.communicate(timeout=int(seconds) + 10)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
    found = {}
    for line in out.splitlines():
        m = re.search(r"Device\s+([0-9A-Fa-f:]{17})\s+(.*)", line)
        if m:
            found[m.group(1)] = m.group(2).strip()
    return {"found": [{"address": a, "name": n} for a, n in found.items()],
            "seconds": int(seconds)}


# --------------------------------------------------------------------------- #
# Audio (PipeWire/WirePlumber via wpctl, PulseAudio-compat via pactl)
# --------------------------------------------------------------------------- #
def _pactl_short(kind):
    if not _which("pactl"):
        return []
    try:
        rc, out, _ = _run(["pactl", "list", "short", kind], timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    if rc != 0:
        return []
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            rows.append({"id": parts[0].strip(), "name": parts[1].strip(),
                         "state": parts[4].strip() if len(parts) > 4 else None})
    return rows


def audio_status():
    status = {
        "wpctl_available": bool(_which("wpctl")),
        "pactl_available": bool(_which("pactl")),
        "service": None,
        "sinks": _pactl_short("sinks"),
        "sources": _pactl_short("sources"),
        "default_sink": None,
        "default_source": None,
    }
    if _which("pactl"):
        status["service"] = "PipeWire (PulseAudio compatibility)"
        for key, arg in (("default_sink", "get-default-sink"),
                         ("default_source", "get-default-source")):
            try:
                rc, out, _ = _run(["pactl", arg], timeout=30)
                if rc == 0:
                    status[key] = out.strip() or None
            except (OSError, subprocess.SubprocessError):
                pass
    elif _which("wpctl"):
        status["service"] = "PipeWire (WirePlumber)"
    cards = _read(proc_root() / "asound" / "cards")
    status["alsa_cards"] = cards
    if not status["sinks"] and not status["sources"]:
        status["note"] = ("No PipeWire/PulseAudio endpoints reported. "
                          "Check that pipewire/wireplumber are running "
                          "(`systemctl --user status pipewire wireplumber`).")
    return status


def _pactl_change(args, what):
    if not _which("pactl"):
        raise DeviceError("pactl not installed (package: pipewire-pulse).")
    rc, out, err = _run(["pactl"] + args, timeout=60)
    if rc != 0:
        raise DeviceError(f"{what} failed: {(err or out)[-300:]}")
    return {"done": True, "command": "pactl " + " ".join(args)}


def audio_set_default(kind, target, confirm=False):
    _require_confirm(confirm, f"setting default audio {kind} to {target}")
    if kind not in ("sink", "source"):
        raise DeviceError("kind must be 'sink' or 'source'.")
    return _pactl_change([f"set-default-{kind}", target],
                         f"setting default {kind}")


def audio_set_volume(percent, mute=None, confirm=False):
    _require_confirm(confirm, "changing audio volume")
    if not (0 <= int(percent) <= 150):
        raise DeviceError("volume must be 0-150 (%).")
    result = _pactl_change(["set-sink-volume", "@DEFAULT_SINK@", f"{int(percent)}%"],
                           "setting volume")
    if mute is not None:
        _pactl_change(["set-sink-mute", "@DEFAULT_SINK@", "1" if mute else "0"],
                      "setting mute")
        result["mute"] = bool(mute)
    result["volume_percent"] = int(percent)
    return result


def _play_wav(path):
    for player in ("pw-play", "aplay"):
        if _which(player):
            rc, out, err = _run([player, path], timeout=30)
            if rc != 0:
                raise DeviceError(
                    f"{player} failed to play the test tone: "
                    f"{(err or out)[-300:]}")
            return player
    raise DeviceError("No audio player found (pw-play from pipewire-utils "
                      "or aplay from alsa-utils).")


def audio_test_output(confirm=False):
    """Play a 1-second 440 Hz tone generated locally. Nothing is
    downloaded; the temp file is removed afterwards."""
    _require_confirm(confirm, "playing an audio output test tone")
    fd, path = tempfile.mkstemp(suffix=".wav", prefix="dayo-audio-test-")
    os.close(fd)
    try:
        with wave.open(path, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(44100)
            import math as _math
            frames = b"".join(
                int(12000 * _math.sin(2 * _math.pi * 440 * i / 44100)
                    ).to_bytes(2, "little", signed=True)
                for i in range(44100))
            wav.writeframes(frames)
        player = _play_wav(path)
        return {"played": True, "player": player,
                "note": "1-second 440 Hz test tone was played."}
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def audio_test_mic(seconds=3, confirm=False):
    """Record `seconds` from the default source with pw-record and
    verify a non-empty WAV came back. The recording is deleted;
    only its size/duration are reported — audio is never kept or sent
    anywhere."""
    _require_confirm(confirm, "recording a microphone test")
    if not (1 <= int(seconds) <= 15):
        raise DeviceError("mic test length must be 1-15 seconds.")
    recorder = None
    for cand in ("pw-record", "parecord"):
        if _which(cand):
            recorder = cand
            break
    if not recorder:
        raise DeviceError("No recorder found (pw-record from pipewire-utils "
                          "or parecord from pulseaudio-utils).")
    fd, path = tempfile.mkstemp(suffix=".wav", prefix="dayo-mic-test-")
    os.close(fd)
    size = 0
    try:
        proc = subprocess.Popen([recorder, path], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        try:
            proc.communicate(timeout=int(seconds))
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
        size = os.path.getsize(path) if os.path.exists(path) else 0
        return {
            "recorded": size > 44,
            "bytes": size,
            "seconds_requested": int(seconds),
            "recorder": recorder,
            "note": ("Audio was captured and verified non-empty, then "
                     "deleted. Dayo does not analyze or keep the content."
                     if size > 44 else
                     "Recorder produced no audio — check the selected "
                     "input device and its mute state."),
        }
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# USB / input / cameras / printers / scanners
# --------------------------------------------------------------------------- #
def usb_devices():
    usb_dir = sysfs_root() / "bus" / "usb" / "devices"
    devices = []
    if not usb_dir.is_dir():
        return devices
    for entry in sorted(usb_dir.iterdir()):
        vid_s = _read(entry / "idVendor")
        pid_s = _read(entry / "idProduct")
        if not vid_s or not pid_s:
            continue
        try:
            vid = int(vid_s, 16)
            pid = int(pid_s, 16)
        except ValueError:
            continue
        drivers = set()
        for sub in entry.iterdir():
            link = sub / "driver"
            if link.is_symlink():
                drivers.add(link.resolve().name)
        compat = compat_status("usb", f"{vid:04x}:{pid:04x}",
                               sorted(drivers)[0] if drivers else None)
        devices.append({
            "name": entry.name,
            "vendor_id": f"{vid:04x}", "product_id": f"{pid:04x}",
            "usb_id": f"{vid:04x}:{pid:04x}",
            "manufacturer": _read(entry / "manufacturer") or _usb_vendor_name(vid),
            "product": _read(entry / "product"),
            "serial": _read(entry / "serial"),
            "speed": _read(entry / "speed"),
            "device_class": _read(entry / "bDeviceClass"),
            "drivers": sorted(drivers),
            "compatibility": compat["status"],
            "compatibility_evidence": compat["evidence"],
        })
    return devices


def input_devices():
    text = _read(proc_root() / "bus" / "input" / "devices", "") or ""
    devices = []
    current = {}
    for line in text.splitlines() + [""]:
        if line.startswith("N: Name="):
            current["name"] = line.split("=", 1)[1].strip().strip('"')
        elif line.startswith("H: Handlers="):
            current["handlers"] = line.split("=", 1)[1].strip().split()
        elif line.startswith("P: Phys="):
            current["phys"] = line.split("=", 1)[1].strip()
        elif not line.strip() and current.get("name"):
            handlers = current.get("handlers", [])
            lname = current["name"].lower()
            if any(h.startswith("mouse") for h in handlers) \
                    or "touchpad" in lname or "trackpoint" in lname:
                kind = "Touchpad" if "touch" in lname else "Mouse"
            elif "touchscreen" in lname or "touch" in lname and "screen" in lname:
                kind = "Touchscreen"
            elif "kbd" in handlers or "keyboard" in lname:
                kind = "Keyboard"
            elif "event" in " ".join(handlers):
                kind = "Input device"
            else:
                kind = "Input device"
            devices.append({"name": current["name"], "kind": kind,
                            "handlers": handlers, "phys": current.get("phys")})
            current = {}
    return devices


def cameras():
    v4l = sysfs_root() / "class" / "video4linux"
    devices = []
    if v4l.is_dir():
        for entry in sorted(v4l.iterdir()):
            name = _read(entry / "name")
            if name:
                devices.append({"device": entry.name, "name": name,
                                "source": "video4linux"})
    return devices


def printers():
    result = {"available": False, "printers": [], "default": None}
    if _which("lpstat"):
        try:
            rc, out, _ = _run(["lpstat", "-p"], timeout=30)
            if rc == 0:
                result["available"] = True
                for line in out.splitlines():
                    m = re.match(r"printer\s+(\S+)\s+(.*)", line)
                    if m:
                        result["printers"].append(
                            {"name": m.group(1), "status": m.group(2).strip()})
            rc2, out2, _ = _run(["lpstat", "-d"], timeout=30)
            if rc2 == 0:
                m = re.search(r"system default destination:\s*(\S+)", out2)
                if m:
                    result["default"] = m.group(1)
        except (OSError, subprocess.SubprocessError):
            pass
    if not result["available"]:
        result["note"] = ("CUPS/discovery tools (lpstat) not available; "
                          "printers managed by the system print settings.")
    if not _which("lpstat") and not _which("systemd"):
        pass
    return result


def scanners():
    result = {"available": False, "scanners": []}
    if _which("scanimage"):
        try:
            rc, out, _ = _run(["scanimage", "-L"], timeout=60)
            if rc == 0:
                result["available"] = True
                for line in out.splitlines():
                    line = line.strip()
                    if line and "No scanners" not in line and (
                            "found" in line or ":" in line):
                        result["scanners"].append(line)
                result["scanners"] = [s for s in result["scanners"]
                                      if "No scanners" not in s]
        except (OSError, subprocess.SubprocessError):
            pass
    if not result["available"]:
        result["note"] = ("SANE tools (scanimage) not available or no "
                          "scanner responded.")
    return result


# --------------------------------------------------------------------------- #
# Battery / sensors
# --------------------------------------------------------------------------- #
def batteries():
    result = []
    ps_dir = sysfs_root() / "class" / "power_supply"
    if not ps_dir.is_dir():
        return result

    def num(entry, name):
        value = _read(entry / name)
        try:
            return int(value) if value is not None else None
        except ValueError:
            return None

    for entry in sorted(ps_dir.iterdir()):
        if _read(entry / "type") not in ("Battery", None):
            continue
        now = num(entry, "energy_now")
        full = num(entry, "energy_full")
        charge_now = num(entry, "charge_now")
        charge_full = num(entry, "charge_full")
        health = None
        design = num(entry, "energy_full_design") or num(entry, "charge_full_design")
        current_full = full or charge_full
        if design and current_full:
            health = round(100.0 * current_full / design, 1)
        result.append({
            "name": entry.name,
            "capacity_percent": num(entry, "capacity"),
            "status": _read(entry / "status"),
            "health_percent": health,
            "cycle_count": num(entry, "cycle_count"),
            "manufacturer": _read(entry / "manufacturer"),
            "model": _read(entry / "model_name"),
            "present": (_read(entry / "present") != "0"),
        })
    return result


def sensors():
    result = []
    hwmon = sysfs_root() / "class" / "hwmon"
    if not hwmon.is_dir():
        return result
    for entry in sorted(hwmon.iterdir()):
        chip = _read(entry / "name") or entry.name
        for item in sorted(entry.iterdir()):
            if re.fullmatch(r"temp\d+_input", item.name):
                label = _read(entry / item.name.replace("_input", "_label")) or item.name
                raw = _read(item)
                try:
                    milli = int(raw) if raw is not None else None
                except ValueError:
                    milli = None
                result.append({
                    "chip": chip, "sensor": label,
                    "temperature_c": (milli / 1000.0 if milli is not None else None),
                })
            elif re.fullmatch(r"fan\d+_input", item.name):
                result.append({"chip": chip, "sensor": item.name.replace("_input", ""),
                               "rpm": _read(item)})
    return result


# --------------------------------------------------------------------------- #
# Driver Center
# --------------------------------------------------------------------------- #
def drivers_overview():
    return {
        "kernel": kernel_release(),
        "loaded_modules": kernel_modules(),
        "installed_driver_packages": _dpkg_installed(
            [r"nvidia.*", r"firmware-.*", r"linux-firmware",
             r".*-microcode", r"bcmwl-.*", r"broadcom-sta-.*"]),
        "missing_firmware_candidates": missing_firmware_candidates(),
        "nvidia": nvidia_driver_options(),
        "firmware_updates": {
            "tool": "fwupd" if _which("fwupdmgr") else None,
            "note": ("Firmware updates are handled by fwupd/LVFS via "
                     "`fwupdmgr refresh && fwupdmgr update` or the "
                     "graphical firmware updater. Dayo never downloads "
                     "drivers from unverified websites."
                     if _which("fwupdmgr") else
                     "fwupdmgr not found; firmware update tooling is "
                     "provided by the fwupd package."),
        },
    }


def _appcenter():
    try:
        from dayo_appcenter import engine as appcenter
        return appcenter
    except ImportError as exc:
        raise DeviceError(
            "The Dayo App Center engine (dayoos-appcenter) is required "
            "for driver package operations and is not available.") from exc


def driver_install(package, confirm=False, progress=None, cancel_event=None):
    """Install a distribution-archive driver package through the App
    Center transaction engine (confirmation + admin + lock + history
    all enforced there)."""
    _require_confirm(confirm, f"installing driver package {package}")
    _require_admin(f"install driver {package}")
    return _appcenter().apt_install(package, confirm=True,
                                    progress=progress,
                                    cancel_event=cancel_event)


def driver_remove(package, confirm=False, progress=None, cancel_event=None):
    _require_confirm(confirm, f"removing driver package {package}")
    _require_admin(f"remove driver {package}")
    return _appcenter().apt_remove(package, confirm=True,
                                   progress=progress,
                                   cancel_event=cancel_event)


# --------------------------------------------------------------------------- #
# Diagnostics (non-destructive) + overview
# --------------------------------------------------------------------------- #
def diagnostics():
    diag = {
        "kernel": kernel_release(),
        "cpu": cpu_info(),
        "memory": memory_info(),
        "gpus": gpus(),
        "storage": storage_devices(),
        "network": network_interfaces(),
        "missing_firmware": missing_firmware_candidates(),
        "audio": audio_status(),
        "bluetooth": bluetooth_status(),
        "batteries": batteries(),
        "sensors": sensors(),
        "usb_count": len(usb_devices()),
        "input_count": len(input_devices()),
    }
    # Kernel error log when readable (dmesg often needs root; degrade honestly)
    diag["kernel_log"] = {"readable": False}
    if _which("dmesg"):
        try:
            rc, out, err = _run(["dmesg"], timeout=30)
            if rc == 0:
                errors = [l for l in out.splitlines()
                          if re.search(r"(error|fail|firmware.*missing)",
                                       l, re.I)]
                diag["kernel_log"] = {
                    "readable": True,
                    "error_lines": len(errors),
                    "sample": errors[:5],
                }
            else:
                diag["kernel_log"] = {
                    "readable": False,
                    "note": f"dmesg exited {rc}: {(err or '').strip()[:200]} "
                            "(reading the kernel log may require root)"}
        except (OSError, subprocess.SubprocessError) as exc:
            diag["kernel_log"] = {"readable": False, "note": str(exc)}
    diag["notes"] = ("Diagnostics are read-only: no stress tests are run. "
                     "Tests that generate load or sound require explicit "
                     "confirmation in their own actions.")
    return diag


def overview():
    pci = pci_devices()
    displays = [d for d in pci if d["category"] == "Display controller"]
    nets = [d for d in pci if d["category"] == "Network controller"]
    return {
        "kernel": kernel_release(),
        "cpu": cpu_info(),
        "memory": memory_info(),
        "pci_device_count": len(pci),
        "display_controllers": len(displays),
        "network_controllers": len(nets),
        "storage_devices": len(storage_devices()),
        "network_interfaces": len(network_interfaces()),
        "usb_devices": len(usb_devices()),
        "input_devices": len(input_devices()),
        "cameras": len(cameras()),
        "batteries": batteries(),
        "missing_firmware_candidates": len(missing_firmware_candidates()),
        "tools": {t: bool(_which(t)) for t in
                  ("lspci", "lsusb", "lsblk", "smartctl", "nmcli",
                   "bluetoothctl", "wpctl", "pactl", "fwupdmgr", "glxinfo")},
    }
