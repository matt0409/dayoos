"""Disk & filesystem maintenance for Dayo OS (Phase 19).

Read-only analysis plus guarded guidance:
- usage/mount state (Device Manager + statvfs),
- SMART where smartctl exists (never claimed otherwise),
- filesystem type/error heuristics,
- TRIM support detection (fstrim capability file) and a
  *plan* for weekly TRIM via the scheduler's service unit —
  trimming is only enabled where the device/filesystem
  supports it, and stays user-confirmed,
- repair guidance that refuses to run destructive checks on
  mounted filesystems and never auto-executes repairs.
"""

import shutil
from pathlib import Path

from .tasks import _default_runner


def _devices():
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_devices import engine as dev  # noqa: PLC0415
        return dev.storage_devices()
    except Exception:  # noqa: BLE001
        return []


def trim_capability(device_node="/dev/sda", runner=None):
    """Detect discard support without running fstrim."""
    run = runner or _default_runner
    capability = {"device": device_node, "trim_supported": False,
                  "detail": ""}
    # Kernel exposes discard limits per queue.
    queue = Path(f"/sys/block/{Path(device_node).name}/queue")
    discard_max = queue / "discard_max_bytes"
    try:
        value = int(discard_max.read_text().strip())
        capability["trim_supported"] = value > 0
        capability["detail"] = (f"discard_max_bytes={value} "
                                 f"({'TRIM/discard advertised' if value > 0 else 'no discard advertised'})")
    except (OSError, ValueError):
        capability["detail"] = ("queue limits unavailable "
                                "(device absent or not in /sys)")
    capability["fstrim_available"] = shutil.which("fstrim") is not None
    return capability


def trim_plan(device_node="/dev/sda", runner=None):
    cap = trim_capability(device_node, runner=runner)
    steps = []
    if cap["trim_supported"] and cap["fstrim_available"]:
        steps.append(["fstrim", "--verbose", device_node])
        steps.append(["systemctl", "enable", "--now",
                      "fstrim.timer"])
    return {
        "capability": cap,
        "steps": steps,
        "note": ("TRIM is enabled only when the device "
                 "advertises discard AND fstrim exists. "
                 "The weekly fstrim.timer (util-linux) is "
                 "the supported mechanism; this module "
                 "plans, the scheduler/user enables."),
        "supported": bool(steps),
    }


def mount_diagnostics(runner=None):
    run = runner or _default_runner
    issues = []
    try:
        fstab = Path("/etc/fstab").read_text(errors="ignore")
    except OSError:
        fstab = ""
    for line in fstab.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            mountpoint = parts[1]
            if not Path(mountpoint).exists():
                issues.append({
                    "id": "fstab-target-missing",
                    "severity": "warning",
                    "detail": f"fstab mounts {parts[0]} at "
                              f"{mountpoint}, but the "
                              f"mountpoint does not exist.",
                })
    return {"issues": issues,
            "fstab_entries": sum(
                1 for l in fstab.splitlines()
                if l.strip() and not l.strip().startswith("#")),
            "detail": (f"{len(issues)} mount-config issue(s)"
                       if issues else "fstab targets exist")}


def filesystem_errors(devices=None):
    """Heuristic classification from Device Manager facts."""
    devices = _devices() if devices is None else devices
    findings = []
    for device in devices:
        name = device.get("name") or device.get("device") or "?"
        smart = device.get("smart") or {}
        if smart.get("available") and smart.get("health") in (
                "FAIL", "FAILED", "critical"):
            findings.append({
                "device": name, "kind": "hardware-failure",
                "severity": "critical",
                "detail": "SMART reports failure — this is "
                          "hardware damage, not a filesystem "
                          "error. Back up and replace the "
                          "drive.",
            })
        if smart.get("available") and smart.get("health") in (
                "WARNING", "warning"):
            findings.append({
                "device": name, "kind": "hardware-warning",
                "severity": "warning",
                "detail": "SMART pre-failure attributes are "
                          "present — back up soon and watch "
                          "the drive.",
            })
    return findings


def repair_guidance(mountpoint="/"):
    """Non-destructive-first guidance; never executes."""
    return {
        "mountpoint": mountpoint,
        "steps": [
            "1. Back up important data first (Backup Manager).",
            "2. Identify the filesystem: lsblk -f",
            "3. Unmount non-root filesystems before any "
            "check (umount <mountpoint>). NEVER e2fsck a "
            "mounted filesystem.",
            "4. ext4: e2fsck -n <device> (read-only report). "
            "Only with the device unmounted and data backed "
            "up, e2fsck <device> to repair.",
            "5. Root filesystem: boot a Dayo recovery entry "
            "or the live ISO, then check the unmounted root.",
            "6. Btrfs: btrfs scrub start -B <mountpoint> "
            "(read-verify; repairs from redundancy only).",
            "7. If I/O errors persist: the drive is failing "
            "— replace it. Software repair cannot fix "
            "physical damage.",
        ],
        "policy": ("Dayo never auto-runs destructive "
                   "filesystem repair and never repairs a "
                   "mounted filesystem. Checks reported here "
                   "are read-only."),
    }


def overview(runner=None):
    from . import health as _health
    devices = _devices()
    root_cap = trim_capability("/dev/sda", runner=runner)
    return {
        "devices": devices,
        "device_count": len(devices),
        "filesystems": _health.filesystem_rows(),
        "errors": filesystem_errors(devices),
        "mount_diagnostics": mount_diagnostics(runner=runner),
        "trim": trim_plan("/dev/sda", runner=runner),
        "root_trim_capability": root_cap,
        "repair_guidance": repair_guidance(),
        "detail": f"{len(devices)} storage device(s) via "
                  f"Device Manager",
    }
