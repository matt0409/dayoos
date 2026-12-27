"""Dayo Installer support engine (Phase 10).

Roles and boundaries (see docs/DAYO-OS-PHASE10-INSTALLER-AUDIT.md):

* Calamares is the installation engine: it partitions, creates
  filesystems, unpacks LiveOS/squashfs.img, creates users, writes
  fstab and installs GRUB. This module never partitions a disk itself.
* This module provides the safety layer around it: hardware/disk
  inventory (lsblk JSON, sysfs fallback, live-media detection),
  an unprivileged preflight checklist, deterministic partition
  *plans* with strict validation (presented to the user before
  anything runs), post-install target verification (read-only), and
  recovery guidance integrated with Phase 6 Backup & Recovery.
* Launching the installer is confirmation-gated and elevated with
  pkexec when not already root. Passwords are never handled here.

Nothing is simulated: absent tools/disks are reported as absent, and
the planner refuses plans it cannot validate.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

MIB = 1024 * 1024
GIB = 1024 * MIB
MIN_ROOT_BYTES = 8 * GIB          # matches welcome.conf requiredStorage
ESP_SIZE_BYTES = 512 * MIB
BIOSBOOT_SIZE_BYTES = MIB
MIN_ESP_WARN_BYTES = 256 * MIB
SUPPORTED_FILESYSTEMS = ("ext4", "btrfs")
SWAP_MODES = ("file", "partition", "none")
ESP_PARTYPE_GUID = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
MS_BASIC_GUID = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"


class InstallerError(Exception):
    """Refusal or precondition failure with a user-actionable message."""


class ConfirmationRequired(InstallerError):
    pass


# --------------------------------------------------------------------------- #
# Roots (overridable for tests, same convention as dayo_devices)
# --------------------------------------------------------------------------- #
def sysfs_root():
    return Path(os.environ.get("DAYO_SYSFS", "/sys"))


def proc_root():
    return Path(os.environ.get("DAYO_PROC", "/proc"))


def _read(path, default=None):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def _run(args, timeout=120):
    proc = subprocess.run([str(a) for a in args], capture_output=True,
                          text=True, timeout=timeout)
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"Confirmation required for: {what}. Nothing was changed.")


def _align_down(size, unit=MIB):
    return (size // unit) * unit


# --------------------------------------------------------------------------- #
# Firmware / environment facts
# --------------------------------------------------------------------------- #
def firmware_mode():
    override = os.environ.get("DAYO_FIRMWARE") or os.environ.get("DAYO_FIRMWARE_MODE")
    if override:
        value = override.strip().lower()
        if value in ("uefi", "bios"):
            return value
        raise InstallerError(f"Invalid DAYO_FIRMWARE override: {override!r}")
    return "uefi" if (sysfs_root() / "firmware" / "efi").is_dir() else "bios"


def secure_boot_state():
    efivars = sysfs_root() / "firmware" / "efi" / "efivars"
    if not efivars.is_dir():
        return None
    for entry in efivars.glob("SecureBoot-*"):
        try:
            data = entry.read_bytes()
        except OSError:
            continue
        if data:
            return bool(data[-1])
    return None


def machine_arch():
    return platform.machine()


def total_ram_bytes():
    for line in (_read(proc_root() / "meminfo", "") or "").splitlines():
        m = re.match(r"MemTotal:\s+(\d+)\s*kB", line)
        if m:
            return int(m.group(1)) * 1024
    return None


def battery_warnings():
    warnings = []
    ps = sysfs_root() / "class" / "power_supply"
    if not ps.is_dir():
        return warnings
    for entry in sorted(ps.iterdir()):
        if _read(entry / "type") != "Battery":
            continue
        status = _read(entry / "status")
        capacity = _read(entry / "capacity")
        try:
            cap = int(capacity) if capacity is not None else None
        except ValueError:
            cap = None
        if status == "Discharging" and cap is not None and cap < 20:
            warnings.append(
                f"{entry.name} is discharging at {cap}%. Connect AC power "
                "before installing; an interrupted install can corrupt "
                "the target disk.")
    return warnings


# --------------------------------------------------------------------------- #
# Disk inventory (lsblk JSON preferred; sysfs sizes as fallback)
# --------------------------------------------------------------------------- #
def _disk_of(partition_name):
    """sda1 -> sda; nvme0n1p2 -> nvme0n1; mmcblk0p1 -> mmcblk0."""
    name = partition_name
    if re.match(r".*(nvme\d+n\d+|mmcblk\d+|loop\d+)$", name):
        return name
    m = re.match(r"^(.*?)(?:p\d+|\d+)$", name)
    return m.group(1) if m else name


def _live_media_disks():
    """Disks backing /run/live/medium (the install USB must never be a
    target). Returns disk names parsed from /proc/mounts."""
    disks = set()
    for line in (_read(proc_root() / "mounts", "") or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].startswith("/run/live"):
            source = parts[0]
            name = Path(source).name
            # /dev/sdc, /dev/nvme0n1p1 (ISO9660 loop usually /dev/loopN)
            disks.add(_disk_of(name))
    return disks


def _lsblk_inventory():
    if not shutil.which("lsblk"):
        return None
    try:
        rc, out, _ = _run(
            ["lsblk", "-J", "-b", "-o",
             "NAME,SIZE,TYPE,MODEL,VENDOR,SERIAL,TRAN,RM,MOUNTPOINTS,"
             "FSTYPE,PARTTYPE,PARTTYPENAME,PARTFLAGS,LABEL"],
            timeout=60)
        if rc != 0:
            return None
        data = json.loads(out)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    live_disks = _live_media_disks()
    disks = []
    for node in data.get("blockdevices", []):
        if node.get("type") != "disk":
            continue
        partitions = []
        for child in node.get("children") or []:
            parttype = (child.get("parttype") or "").lower()
            partitions.append({
                "name": child.get("name"),
                "device": f"/dev/{child.get('name')}",
                "size_bytes": child.get("size"),
                "fstype": child.get("fstype"),
                "label": child.get("label"),
                "mountpoints": [m for m in (child.get("mountpoints") or []) if m],
                "parttype": child.get("parttype"),
                "parttype_name": child.get("parttypename"),
                "is_esp": parttype == ESP_PARTYPE_GUID,
                "flags": child.get("partflags"),
            })
        name = node.get("name")
        disks.append({
            "name": name,
            "device": f"/dev/{name}",
            "model": node.get("model") or node.get("vendor"),
            "serial": node.get("serial"),
            "size_bytes": node.get("size"),
            "transport": node.get("tran"),
            "removable": node.get("rm") in (True, "1", 1),
            "partitions": partitions,
            "is_live_media": name in live_disks,
            "existing_os_hints": _os_hints(partitions),
        })
    return disks


def _os_hints(partitions):
    """Conservative hints from partition types/filesystems only.
    Mounted-ESP content checks are added where the ESP is mounted."""
    hints = []
    for part in partitions:
        fstype = (part.get("fstype") or "").lower()
        if part.get("is_esp"):
            hints.append(f"{part['name']}: EFI System Partition")
            for mnt in part.get("mountpoints") or []:
                boot = Path(mnt) / "EFI" / "Microsoft" / "Boot" / "bootmgfw.efi"
                if boot.is_file():
                    hints.append(
                        f"{part['name']}: Windows_BOOT detected "
                        "(bootmgfw.efi present on mounted ESP)")
                grub = Path(mnt) / "EFI" / "ubuntu" / "grubx64.efi"
                debian = Path(mnt) / "EFI" / "debian" / "grubx64.efi"
                if grub.is_file() or debian.is_file():
                    hints.append(f"{part['name']}: Linux bootloader present on ESP")
        elif fstype in ("ntfs", "exfat"):
            if not any("Windows" in h for h in hints):
                hints.append(
                    f"{part['name']}: {fstype} filesystem — possibly a "
                    "Windows partition (verify before any dual-boot erase)")
        elif fstype:
            hints.append(f"{part['name']}: {fstype} filesystem")
    return hints


def _sysfs_inventory():
    block_dir = sysfs_root() / "block"
    disks = []
    if not block_dir.is_dir():
        return disks
    live_disks = _live_media_disks()
    for entry in sorted(block_dir.iterdir()):
        name = entry.name
        if name.startswith(("loop", "ram")):
            continue
        size_raw = _read(entry / "size")
        try:
            lsize = int(_read(entry / "queue/logical_block_size", "512"))
            size = int(size_raw) * lsize if size_raw else None
        except ValueError:
            size = None
        disks.append({
            "name": name,
            "device": f"/dev/{name}",
            "model": _read(entry / "device/model"),
            "serial": _read(entry / "device/serial"),
            "size_bytes": size,
            "transport": None,
            "removable": _read(entry / "removable") == "1",
            "partitions": [],
            "is_live_media": name in live_disks,
            "existing_os_hints": [],
            "note": "lsblk unavailable: partition table details unknown.",
        })
    return disks


def disk_inventory():
    disks = _lsblk_inventory()
    if disks is None:
        disks = _sysfs_inventory()
    return disks


def find_disk(name):
    for disk in disk_inventory():
        if disk["name"] == name or disk["device"] == name:
            return disk
    raise InstallerError(f"Disk not found: {name!r}")


def unallocated_bytes(disk, lsblk_free=None):
    """Free space for alongside installs: parted/lsblk can't report raw
    unallocated reliably everywhere; Calamares computes it at install
    time. This helper only sums *known* free space when a caller/tool
    supplies it (e.g. parted JSON), else returns None (unknown)."""
    return lsblk_free


# --------------------------------------------------------------------------- #
# Preflight (unprivileged, read-only)
# --------------------------------------------------------------------------- #
def preflight():
    checks = []

    def add(cid, label, status, detail):
        checks.append({"id": cid, "label": label, "status": status,
                       "detail": detail})

    mode = firmware_mode()
    sb = secure_boot_state()
    add("firmware", "Boot mode", "pass",
        f"{mode.upper()} firmware detected"
        + (f"; Secure Boot {'on' if sb else 'off'}" if sb is not None and mode == "uefi"
           else "; Secure Boot state unknown" if mode == "uefi" else ""))

    arch = machine_arch()
    if arch in ("x86_64", "amd64"):
        add("arch", "CPU architecture", "pass", f"{arch} (Dayo OS amd64 image)")
    elif arch in ("aarch64", "arm64"):
        add("arch", "CPU architecture", "warn",
            f"{arch}: the arm64 ISO path exists but shipped package lists "
            "are amd64-named; installation is unverified on arm64.")
    else:
        add("arch", "CPU architecture", "fail",
            f"{arch} is not a supported Dayo OS install target.")

    ram = total_ram_bytes()
    if ram is None:
        add("ram", "Memory", "unknown", "Could not read MemTotal.")
    elif ram >= 2 * GIB:
        add("ram", "Memory", "pass", f"{ram // MIB} MiB (>= 2 GiB required)")
    else:
        add("ram", "Memory", "warn",
            f"{ram // MIB} MiB — below the 2 GiB installer minimum; "
            "installation may fail or be very slow.")

    disks = disk_inventory()
    targets = [d for d in disks if not d.get("is_live_media")
               and (d.get("size_bytes") or 0) >= MIN_ROOT_BYTES]
    if targets:
        add("disks", "Installation disk", "pass",
            f"{len(targets)} disk(s) with at least "
            f"{MIN_ROOT_BYTES // GIB} GiB available for installation.")
    elif disks:
        add("disks", "Installation disk", "fail",
            "No non-live disk with enough space "
            f"(>= {MIN_ROOT_BYTES // GIB} GiB) was found.")
    else:
        add("disks", "Installation disk", "fail",
            "No storage disks detected at all.")

    if _live_media_disks():
        add("live-media", "Install media protection", "pass",
            "Live boot disk detected and excluded from install targets.")
    else:
        add("live-media", "Install media protection", "unknown",
            "No live-media mounts found (not running from live media, "
            "or detection unavailable). This launcher is intended for "
            "the live session; destructive launch is still guarded.")

    battery = battery_warnings()
    if battery:
        add("battery", "Battery", "warn", " ".join(battery))
    else:
        add("battery", "Battery", "pass", "No battery warning.")

    if shutil.which("calamares"):
        add("calamares", "Installer engine", "pass",
            "Calamares found; it performs partitioning and installation "
            "after its own confirmations.")
    else:
        add("calamares", "Installer engine", "warn",
            "calamares binary not found in PATH (expected inside the "
            "Dayo OS live image; the GUI/CLI launch will refuse elsewhere).")

    if shutil.which("nmcli"):
        add("network", "Network (optional)", "pass",
            "NetworkManager tools present. Networking is not required "
            "to install from the local image.")
    else:
        add("network", "Network (optional)", "warn",
            "nmcli not found; installation works offline, drivers/firmware "
            "updates after installation may need a connection.")

    return {
        "firmware": mode,
        "secure_boot": sb,
        "arch": arch,
        "ram_bytes": ram,
        "disks": disks,
        "checks": checks,
        "ok": all(c["status"] != "fail" for c in checks),
    }


# --------------------------------------------------------------------------- #
# Partition planning + validation (plans only — Calamares executes)
# --------------------------------------------------------------------------- #
def _swap_partition_bytes(ram_bytes):
    if ram_bytes is None:
        return 2 * GIB
    return min(max(2 * GIB, ram_bytes), 8 * GIB)


def _existing_esp(disk):
    for part in disk.get("partitions") or []:
        if part.get("is_esp"):
            return part
    return None


def _check_plan_inputs(disk, firmware, filesystem, swap_mode):
    if filesystem not in SUPPORTED_FILESYSTEMS:
        raise InstallerError(
            f"Filesystem {filesystem!r} is not offered: supported "
            f"filesystems are {list(SUPPORTED_FILESYSTEMS)} (creation "
            "tools shipped in the ISO).")
    if swap_mode not in SWAP_MODES:
        raise InstallerError(f"swap mode must be one of {SWAP_MODES}.")
    if firmware not in ("uefi", "bios"):
        raise InstallerError("firmware must be 'uefi' or 'bios'.")
    if disk.get("is_live_media"):
        raise InstallerError(
            f"{disk.get('device')} is the live install media. Refusing "
            "to plan an installation onto the boot device.")


def plan_auto(disk, firmware=None, filesystem="ext4", swap_mode="file",
              separate_home=False, ram_bytes=None):
    """Erase-whole-disk layout. Summary only; Calamares executes after
    its own confirmation screens."""
    firmware = firmware or firmware_mode()
    _check_plan_inputs(disk, firmware, filesystem, swap_mode)
    total = (disk.get("size_bytes") or 0)
    remaining = total
    parts = []
    esp = _existing_esp(disk)
    if firmware == "uefi":
        if esp:
            parts.append({
                "role": "efi", "label": "EFI system partition (existing)",
                "size_bytes": esp.get("size_bytes"), "filesystem": "vfat",
                "mountpoint": "/boot/efi", "flags": ["esp"],
                "action": "reuse",
                "device": esp.get("device"),
            })
            # Reused ESP keeps its size; new partitions use the rest.
            remaining = total - (esp.get("size_bytes") or 0)
        else:
            parts.append({
                "role": "efi", "label": "EFI system partition",
                "size_bytes": ESP_SIZE_BYTES, "filesystem": "vfat",
                "mountpoint": "/boot/efi", "flags": ["esp"],
                "action": "create",
            })
            remaining -= ESP_SIZE_BYTES
    else:
        parts.append({
            "role": "biosboot", "label": "BIOS boot partition",
            "size_bytes": BIOSBOOT_SIZE_BYTES, "filesystem": None,
            "mountpoint": None, "flags": ["bios_grub"],
            "action": "create",
        })
        remaining -= BIOSBOOT_SIZE_BYTES

    if swap_mode == "partition":
        swap_size = _swap_partition_bytes(ram_bytes)
        parts.append({
            "role": "swap", "label": "Swap partition",
            "size_bytes": swap_size, "filesystem": "swap",
            "mountpoint": None, "flags": [], "action": "create",
        })
        remaining -= swap_size

    if separate_home:
        home_size = _align_down(remaining // 2)
        root_size = remaining - home_size
    else:
        home_size = None
        root_size = remaining
    parts.append({
        "role": "root", "label": "Dayo OS root partition",
        "size_bytes": _align_down(root_size), "filesystem": filesystem,
        "mountpoint": "/", "flags": [], "action": "create",
    })
    if home_size:
        parts.append({
            "role": "home", "label": "Dayo OS home partition",
            "size_bytes": _align_down(home_size), "filesystem": filesystem,
            "mountpoint": "/home", "flags": [], "action": "create",
        })
    return {
        "mode": "erase",
        "disk": disk.get("device"),
        "disk_name": disk.get("name"),
        "firmware": firmware,
        "filesystem": filesystem,
        "swap_mode": swap_mode,
        "separate_home": bool(separate_home),
        "partitions": parts,
        "warnings": [
            "ERASE mode: Calamares will erase the entire disk. All "
            "existing partitions and data on this disk will be lost.",
            "This plan is a preview. The installer (Calamares) asks for "
            "further confirmation before executing.",
        ] + (disk.get("existing_os_hints") or []),
    }


def plan_alongside(disk, free_bytes, firmware=None, filesystem="ext4",
                   swap_mode="file", ram_bytes=None):
    """Install into verified free space, preserving existing partitions.
    free_bytes must come from a real measurement (parted/lsblk by the
    caller); unknown free space is refused rather than guessed."""
    firmware = firmware or firmware_mode()
    _check_plan_inputs(disk, firmware, filesystem, swap_mode)
    if free_bytes is None:
        raise InstallerError(
            "Free space on the target could not be measured. Measure it "
            "(e.g. parted) and pass it explicitly; Dayo will not guess "
            "space next to existing operating systems.")
    parts = []
    remaining = int(free_bytes)
    esp = _existing_esp(disk)
    if firmware == "uefi" and not esp:
        if remaining - ESP_SIZE_BYTES < MIN_ROOT_BYTES:
            raise InstallerError(
                "Not enough free space for an EFI partition plus the "
                f"minimum {MIN_ROOT_BYTES // GIB} GiB root partition.")
        parts.append({
            "role": "efi", "label": "EFI system partition (new, in free space)",
            "size_bytes": ESP_SIZE_BYTES, "filesystem": "vfat",
            "mountpoint": "/boot/efi", "flags": ["esp"], "action": "create",
        })
        remaining -= ESP_SIZE_BYTES
    elif firmware == "uefi" and esp:
        parts.append({
            "role": "efi", "label": "EFI system partition (existing, shared)",
            "size_bytes": esp.get("size_bytes"), "filesystem": "vfat",
            "mountpoint": "/boot/efi", "flags": ["esp"], "action": "reuse",
            "device": esp.get("device"),
        })
    if swap_mode == "partition":
        swap_size = _swap_partition_bytes(ram_bytes)
        if remaining - swap_size < MIN_ROOT_BYTES:
            raise InstallerError(
                "Not enough free space for swap plus the minimum root "
                "partition. Choose swap mode 'file' or free more space.")
        parts.append({
            "role": "swap", "label": "Swap partition",
            "size_bytes": swap_size, "filesystem": "swap",
            "mountpoint": None, "flags": [], "action": "create",
        })
        remaining -= swap_size
    if remaining < MIN_ROOT_BYTES:
        raise InstallerError(
            f"Only {remaining // MIB} MiB free — Dayo OS needs at least "
            f"{MIN_ROOT_BYTES // GIB} GiB for the root partition.")
    parts.append({
        "role": "root", "label": "Dayo OS root partition (in free space)",
        "size_bytes": _align_down(remaining), "filesystem": filesystem,
        "mountpoint": "/", "flags": [], "action": "create",
    })
    return {
        "mode": "alongside",
        "disk": disk.get("device"),
        "disk_name": disk.get("name"),
        "firmware": firmware,
        "filesystem": filesystem,
        "swap_mode": swap_mode,
        "separate_home": False,
        "partitions": parts,
        "warnings": [
            "ALONGSIDE mode: existing partitions are preserved by this "
            "plan, but partitioning always carries risk. Back up first "
            "(Dayo Backup Manager). Dual-boot success is NOT guaranteed "
            "without testing this exact configuration.",
        ] + (disk.get("existing_os_hints") or []),
    }


def validate_plan(plan, disk=None):
    """Strict structural validation. Returns {valid, errors, warnings}."""
    errors = []
    warnings = []
    parts = plan.get("partitions") or []
    firmware = plan.get("firmware")
    if not parts:
        errors.append("Plan has no partitions.")
    roles = [p.get("role") for p in parts]
    if roles.count("root") != 1:
        errors.append("Plan must contain exactly one root partition.")
    mountpoints = [p.get("mountpoint") for p in parts if p.get("mountpoint")]
    if len(mountpoints) != len(set(mountpoints)):
        errors.append(f"Duplicate mountpoints in plan: {mountpoints}.")
    for part in parts:
        role = part.get("role")
        fs = part.get("filesystem")
        size = part.get("size_bytes")
        if role == "root":
            if fs not in SUPPORTED_FILESYSTEMS:
                errors.append(
                    f"Root filesystem {fs!r} is not supported "
                    f"(supported: {list(SUPPORTED_FILESYSTEMS)}).")
            if part.get("mountpoint") != "/":
                errors.append("Root partition must mount at '/'.")
            if size is not None and size < MIN_ROOT_BYTES:
                errors.append(
                    f"Root partition is {size // MIB} MiB; minimum is "
                    f"{MIN_ROOT_BYTES // GIB} GiB.")
        elif role == "home":
            if fs not in SUPPORTED_FILESYSTEMS:
                errors.append(f"Home filesystem {fs!r} is not supported.")
            if part.get("mountpoint") != "/home":
                errors.append("Home partition must mount at '/home'.")
        elif role == "efi":
            if fs != "vfat":
                errors.append("EFI system partition must be vfat.")
            if part.get("mountpoint") != "/boot/efi":
                errors.append("EFI partition must mount at '/boot/efi'.")
            if part.get("action") == "create" and size is not None \
                    and size < MIN_ESP_WARN_BYTES:
                warnings.append(
                    f"EFI partition is only {size // MIB} MiB; 256 MiB+ "
                    "is recommended.")
        elif role == "swap":
            if fs != "swap":
                errors.append("Swap partition filesystem must be 'swap'.")
        elif role == "biosboot":
            if fs is not None:
                warnings.append("BIOS boot partition should have no filesystem.")
        else:
            errors.append(f"Unknown partition role {role!r}.")
        if size is not None and size <= 0:
            errors.append(f"Partition {part.get('label')} has non-positive size.")
    if firmware == "uefi" and "efi" not in roles:
        errors.append("UEFI plan has no EFI system partition.")
    if firmware == "bios" and "efi" in roles:
        errors.append("BIOS plan must not contain an EFI partition.")
    if firmware == "bios" and plan.get("mode") == "erase" \
            and "biosboot" not in roles:
        warnings.append(
            "Erase-mode BIOS/GPT plan has no BIOS boot partition; "
            "Calamares/GRUB may still install to the MBR — verify in "
            "the installer summary.")
    if disk is not None:
        total = disk.get("size_bytes")
        created = sum(p.get("size_bytes") or 0 for p in parts
                      if p.get("action") == "create")
        if total is not None and created > total:
            errors.append(
                f"Created partitions ({created // MIB} MiB) exceed disk "
                f"size ({total // MIB} MiB).")
        if disk.get("is_live_media"):
            errors.append(
                "Target disk is the live install media — refusing.")
    return {"valid": not errors, "errors": errors, "warnings": warnings}


# --------------------------------------------------------------------------- #
# Post-install target verification (read-only)
# --------------------------------------------------------------------------- #
def verify_target(mountpoint):
    root = Path(mountpoint)
    checks = []

    def add(cid, label, ok, detail, severity="fail"):
        checks.append({"id": cid, "label": label,
                       "status": "pass" if ok else severity, "detail": detail})

    if not root.is_dir():
        return {"target": str(root), "valid": False,
                "checks": [{"id": "exists", "label": "Target exists",
                            "status": "fail",
                            "detail": f"{root} is not a directory."}]}
    add("exists", "Target exists", True, str(root))

    kernel = sorted((root / "boot").glob("vmlinuz*"))
    initrd = sorted((root / "boot").glob("initrd.img*")) + \
        sorted((root / "boot").glob("initramfs*.img"))
    add("kernel", "Kernel present", bool(kernel),
        ", ".join(p.name for p in kernel) or "no /boot/vmlinuz* found")
    add("initrd", "Initramfs present", bool(initrd),
        ", ".join(p.name for p in initrd) or "no initramfs image found")

    grub_cfg = root / "boot" / "grub" / "grub.cfg"
    add("grub", "GRUB configuration", grub_cfg.is_file(),
        str(grub_cfg) if grub_cfg.is_file() else "boot/grub/grub.cfg missing")

    efi_root = root / "boot" / "efi" / "EFI"
    efi_entries = sorted(p.name for p in efi_root.iterdir()) \
        if efi_root.is_dir() else []
    add("efi", "EFI boot entries (UEFI installs)", bool(efi_entries),
        (", ".join(efi_entries) if efi_entries else
         "boot/efi/EFI missing/empty — expected fail on BIOS installs, "
         "a problem on UEFI installs"), severity="warn")

    fstab = root / "etc" / "fstab"
    fstab_text = _read(fstab, "") or ""
    has_root = any(line.strip().startswith(("UUID=", "LABEL=", "/dev/"))
                   and re.search(r"\s/\s", line)
                   for line in fstab_text.splitlines()
                   if line.strip() and not line.strip().startswith("#"))
    add("fstab", "fstab covers /", bool(fstab.is_file() and has_root),
        "root entry present" if has_root else
        "no root (/) entry found in etc/fstab")

    passwd = _read(root / "etc" / "passwd", "") or ""
    users = []
    for line in passwd.splitlines():
        parts = line.split(":")
        if len(parts) >= 3 and parts[2].isdigit() and int(parts[2]) >= 1000 \
                and parts[0] not in ("nobody",):
            users.append(parts[0])
    add("user", "User account present", bool(users),
        (f"{len(users)} regular user(s): " + ", ".join(users) if users
         else "no uid>=1000 account in etc/passwd"))
    add("liveuser-absent", "liveuser removed", "liveuser" not in passwd and
        not (root / "etc/sudoers.d/liveuser").exists(),
        "passwordless liveuser absent from target" if "liveuser" not in passwd
        else "WARNING: liveuser still present in target passwd")

    add("os-release", "OS identity", (root / "etc/os-release").is_file(),
        _read(root / "etc/os-release", "missing").splitlines()[0]
        if (root / "etc/os-release").is_file() else "etc/os-release missing")

    valid = all(c["status"] == "pass" for c in checks
                if c["id"] not in ("efi",))
    return {"target": str(root), "valid": valid, "checks": checks,
            "note": "Read-only check. Passwords/hashes are never read."}


# --------------------------------------------------------------------------- #
# Recovery guidance + launches (Phase 6 integration)
# --------------------------------------------------------------------------- #
def recovery_info():
    return (
        "DAYO OS RECOVERY\n"
        "================\n"
        "0. If you have a Dayo Backup (Phase 6), restore first: open the\n"
        "   Dayo Backup Manager (dayo-backup-manager) or run\n"
        "   `dayo-backup` from any bootable Dayo medium. Restore is\n"
        "   verify-by-default (SHA-256 manifests). Data already\n"
        "   overwritten by partitioning cannot be recovered.\n\n"
        "1. Bootloader repair (from live media):\n"
        "   - Mount the installed root at /mnt and its EFI partition at\n"
        "     /mnt/boot/efi (UEFI) or note the BIOS disk.\n"
        "   - Chroot:  sudo mount --bind /dev /mnt/dev && sudo mount --bind\n"
        "     /proc /mnt/proc && sudo mount --bind /sys /mnt/sys\n"
        "     sudo chroot /mnt\n"
        "   - UEFI:  grub-install --target=x86_64-efi --efi-directory=/boot/efi\n"
        "            --bootloader-id=dayoos && update-grub\n"
        "     (Debian/Ubuntu GRUB uses update-grub; Dayo's shipped GRUB\n"
        "     configuration is regenerated the same way.)\n"
        "   - BIOS:  grub-install /dev/sdX   (the installed system's disk)\n"
        "            && update-grub\n"
        "   - Non-graphical emergency boot: GRUB menu -> 'e' -> add\n"
        "     `nomodeset` -> Ctrl+X.\n\n"
        "2. Rebuild initramfs: inside the chroot run `dracut -f`\n"
        "   (Dayo ships dracut), or `update-initramfs -u` if present.\n\n"
        "3. Filesystem check: from live media run `fsck` on the UNMOUNTED\n"
        "   partition (e.g. `sudo fsck /dev/sda2`). Never fsck a mounted\n"
        "   root filesystem.\n\n"
        "4. Interrupted installation: the target is incomplete. Re-run the\n"
        "   installer and choose the target again (it will repartition\n"
        "   per your confirmed plan) rather than trying to boot a\n"
        "   half-installed system.\n\n"
        "5. Forgotten password: boot live media, mount the target, chroot,\n"
        "   and use `passwd <user>` inside the chroot (requires physical\n"
        "   access to the machine — by design).\n"
    )


def launch_installer(confirm=False):
    """Launch Calamares (the installation engine) elevated. Blocking:
    returns after the installer exits. Confirmation is mandatory and
    the caller (GUI/CLI) must already have shown the target disk and
    plan warnings."""
    _require_confirm(
        confirm,
        "launching the Calamares installer, which can erase the target disk")
    if not shutil.which("calamares"):
        if not shutil.which("pkexec"):
            raise InstallerError(
                "Neither calamares nor pkexec was found. Run this from "
                "the Dayo OS live session.")
        raise InstallerError(
            "calamares binary not found in PATH (expected inside the "
            "Dayo OS live image).")
    elevated = False
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        if not shutil.which("pkexec"):
            raise InstallerError(
                "pkexec not found; cannot elevate to run the installer.")
        argv = ["pkexec", "calamares"]
        elevated = True
    else:
        argv = ["calamares"]
    rc, out, err = _run(argv, timeout=86400)
    return {"argv": argv, "elevated": elevated, "returncode": rc,
            "output_tail": (out + err)[-500:]}


def launch_backup_tool():
    """Open the Phase 6 Dayo Backup Manager GUI if present."""
    binary = shutil.which("dayo-backup-manager")
    if not binary:
        raise InstallerError(
            "dayo-backup-manager not found (package: dayoos-backup). "
            "The `dayo-backup` CLI may still be available.")
    proc = subprocess.Popen([binary], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    return {"launched": binary, "pid": proc.pid}
