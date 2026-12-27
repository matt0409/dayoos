"""Disk & partition operations (§5/§6/§12).

Detection via lsblk + /proc/mounts. Live mount/unmount/
eject go through udisksctl when present (polkit-owned);
otherwise honest guidance. Format and fsck are
*guarded plans*: builders exist, but execution refuses
mounted targets, system-disk targets (any device hosting
/, /boot, /esp mounts), and always requires explicit
confirmation naming the exact device. SMART/NVMe health
is parsed from smartctl/nvme output when tools exist;
missing readings are reported as unknown — never as
"healthy".
"""

import json
import re
from pathlib import Path

from . import audit, proc as _proc, storage as _storage

SYSTEM_MOUNTPOINTS = {"/", "/boot", "/boot/efi", "/esp",
                      "/etc", "/usr", "/var", "/home"}
FORMAT_TOOLS = {
    "ext4": ("mkfs.ext4", ["-L", "{label}"]),
    "vfat": ("mkfs.vfat", ["-n", "{label}"]),
    "exfat": ("mkfs.exfat", ["-n", "{label}"]),
    "xfs": ("mkfs.xfs", ["-L", "{label}"]),
    "btrfs": ("mkfs.btrfs", ["-L", "{label}"]),
    "ntfs": ("mkntfs", ["-Q", "-L", "{label}"]),
    "f2fs": ("mkfs.f2fs", ["-l", "{label}"]),
}


class DiskError(Exception):
    pass


def _mounted_points(devices_list):
    points = set()
    for dev in devices_list or []:
        for mp in dev.get("mountpoints") or []:
            points.add(mp)
    return points


def system_devices():
    """Devices hosting system mountpoints (protected)."""
    protected = {}
    for mount in _storage.mounts():
        if mount["mountpoint"] in SYSTEM_MOUNTPOINTS:
            protected[mount["mountpoint"]] = mount["source"]
    return protected


def _is_system_target(device, devices_list=None):
    protected = system_devices()
    if not protected:
        return False, ""
    sources = set(protected.values())
    name = Path(device).name
    for source in sources:
        if Path(source).name == name:
            point = next(k for k, v in protected.items()
                         if v == source)
            return True, point
    # partitions of a protected disk: /dev/sda2 vs /dev/sda
    if devices_list:
        for dev in devices_list:
            if dev.get("name") == name:
                hits = [mp for mp in
                        dev.get("mountpoints") or []
                        if mp in SYSTEM_MOUNTPOINTS]
                if hits:
                    return True, hits[0]
                parent = dev.get("parent")
                if parent and any(
                        Path(s).name == parent
                        for s in sources):
                    return True, \
                        "partition of system disk " \
                        + parent
    return False, ""


def mount(device, runner=None):
    tool = _proc.which("udisksctl")
    if not tool and runner is None:
        return {"mounted": False,
                "detail": "udisksctl (udisks2) not "
                          "present; mount via Dolphin/"
                          "Disks or install udisks2"}
    label = device if str(device).startswith("/dev/") \
        else f"/dev/{device}"
    rc, out, err = _proc.run(
        [tool or "udisksctl", "mount", "-b", label],
        timeout=60, runner=runner)
    if rc != 0:
        raise DiskError(
            f"mount failed: {(err or out).strip()[:300]}")
    audit.record("disk.mount", label)
    return {"mounted": True, "device": label,
            "output": out.strip()[:300]}


def unmount(mountpoint, runner=None):
    point = str(mountpoint)
    if Path(point) in (Path("/"), Path("/boot")):
        raise DiskError(
            f"refusing to unmount system path {point}")
    tool = _proc.which("udisksctl")
    if not tool and runner is None:
        return {"unmounted": False,
                "detail": "udisksctl not present; "
                          "unmount via Dolphin/Disks "
                          "or as administrator"}
    rc, out, err = _proc.run(
        [tool or "udisksctl", "unmount", "-p", point],
        timeout=60, runner=runner)
    if rc != 0:
        raise DiskError(
            f"unmount failed: {(err or out).strip()[:300]}")
    audit.record("disk.unmount", point)
    return {"unmounted": True, "mountpoint": point,
            "output": out.strip()[:300]}


def eject(device, runner=None):
    label = device if str(device).startswith("/dev/") \
        else f"/dev/{device}"
    bad, where = _is_system_target(label)
    if bad:
        raise DiskError(
            f"refusing to eject system device {label} "
            f"({where})")
    tool = _proc.which("udisksctl")
    if not tool and runner is None:
        return {"ejected": False,
                "detail": "udisksctl not present; "
                          "eject via Dolphin/Disks"}
    rc, out, err = _proc.run(
        [tool or "udisksctl", "power-off", "-b", label],
        timeout=60, runner=runner)
    if rc != 0:
        raise DiskError(
            f"eject failed: {(err or out).strip()[:300]}")
    audit.record("disk.eject", label)
    return {"ejected": True, "device": label,
            "output": out.strip()[:300]}


def format_plan(device, fstype="ext4", label="DAYO",
                confirm=False, typed_name=None,
                runner=None):
    """Build (never auto-run) a format command.

    Requires: explicit confirm, the exact device echoed
    back in typed_name, not mounted, not a system disk.
    Execution still needs root (mkfs) — Dayo runs it
    only via the privileged helper path when the caller
    supplies a runner; default returns the plan."""
    if fstype not in FORMAT_TOOLS:
        raise DiskError(
            f"unsupported fstype {fstype!r} (choose: "
            f"{', '.join(sorted(FORMAT_TOOLS))})")
    if not confirm:
        raise DiskError(
            "formatting destroys ALL data on the target; "
            "explicit confirmation required")
    dev_path = device if str(device).startswith("/dev/") \
        else f"/dev/{device}"
    if typed_name != dev_path and \
            typed_name != Path(device).name:
        raise DiskError(
            "type the exact target device to confirm "
            f"(expected {dev_path})")
    devs = _storage.devices(runner=runner).get("devices") \
        if runner is None or True else []
    bad, where = _is_system_target(dev_path, devs or [])
    if bad:
        raise DiskError(
            f"refusing to format system device "
            f"{dev_path} ({where})")
    mounted = _mounted_points(devs or [])
    for mount in _storage.mounts():
        if Path(mount["source"]).name == \
                Path(dev_path).name:
            raise DiskError(
                f"{dev_path} is mounted at "
                f"{mount['mountpoint']}; unmount first")
    tool_name, args_template = FORMAT_TOOLS[fstype]
    tool = _proc.which(tool_name)
    argv = [tool or tool_name]
    for arg in args_template:
        argv.append(arg.replace("{label}", str(label)))
    argv.append(dev_path)
    audit.record("disk.format_plan", dev_path,
                 fstype=fstype)
    return {
        "planned": True, "executed": False,
        "device": dev_path, "fstype": fstype,
        "label": label, "argv": argv,
        "tool_present": tool is not None,
        "warning": f"ALL data on {dev_path} will be "
                   f"permanently erased ({fstype}, "
                   f"label {label!r}).",
        "detail": "plan built; run as administrator "
                  "or via the privileged helper. Dayo "
                  "never formats automatically.",
    }


def fsck_plan(device, runner=None):
    dev_path = device if str(device).startswith("/dev/") \
        else f"/dev/{device}"
    for mount in _storage.mounts():
        if Path(mount["source"]).name == \
                Path(dev_path).name:
            raise DiskError(
                f"refusing fsck on mounted {dev_path} "
                f"({mount['mountpoint']}); unmount first")
    bad, where = _is_system_target(dev_path)
    if bad:
        raise DiskError(
            f"refusing fsck of system device "
            f"{dev_path} ({where}) while running")
    tool = _proc.which("fsck")
    return {"planned": True, "executed": False,
            "argv": [tool or "fsck", "-n", dev_path],
            "tool_present": tool is not None,
            "detail": "-n = check only (no repair); "
                      "repairs need unmounted device "
                      "as administrator"}


def parse_smart(text):
    """Extract headline fields from `smartctl -a` text."""
    out = {"raw_available": bool(text)}
    if not text:
        return out
    m = re.search(r"SMART overall-health self-assessment "
                  r"test result:\s*(\S+.*)", text)
    if m:
        out["overall"] = m.group(1).strip()
    m = re.search(r"Temperature_Celsius.*?\|\s*"
                  r"(-?\d+)\s", text)
    if m:
        out["temperature_c"] = int(m.group(1))
    m = re.search(r"Power_On_Hours.*?\|\s*(\d+)", text)
    if m:
        out["power_on_hours"] = int(m.group(1))
    m = re.search(r"Percentage Used\s*:\s*(\d+)%", text)
    if m:
        out["percentage_used"] = int(m.group(1))
    m = re.search(r"Available Spare\s*:\s*(\d+)%", text)
    if m:
        out["available_spare_percent"] = int(m.group(1))
    m = re.search(r"Media and Data Integrity Errors\s*:\s*("
                  r"\d+)", text)
    if m:
        out["media_errors"] = int(m.group(1))
    m = re.search(r"Model (?:Number|Family):\s*(.+)", text)
    if m:
        out["model"] = m.group(1).strip()
    m = re.search(r"Serial Number:\s*(.+)", text)
    if m:
        out["serial"] = m.group(1).strip()
    return out


def disk_health(device, runner=None):
    """SMART/NVMe readings when tools exist. Unknown is
    reported as unknown — never as healthy."""
    name = Path(device).name if "/" in str(device) \
        else str(device)
    dev_path = device if str(device).startswith("/dev/") \
        else f"/dev/{name}"
    smartctl = _proc.which("smartctl")
    nvme = _proc.which("nvme")
    # NVMe via smartctl is the common path on Dayo ISO
    # (smartmontools ships); nvme-cli is the fallback.
    if smartctl or runner is not None:
        try:
            rc, out, err = _proc.run(
                [smartctl or "smartctl", "-a", dev_path],
                timeout=60, runner=runner)
        except _proc.ProcError as exc:
            return {"device": dev_path,
                    "available": False,
                    "status": "unknown",
                    "verdict": "unknown — smartctl "
                               "could not run",
                    "detail": str(exc)}
        parsed = parse_smart(out)
        parsed.update({
            "device": dev_path,
            "available": rc == 0 and bool(out),
            "via": "smartctl -a"})
        overall = parsed.get("overall", "")
        if "PASSED" in overall:
            parsed["status"] = "pass"
            parsed["verdict"] = "drive reports PASSED"
        elif "FAILED" in overall or "THRESHOLD" in overall:
            parsed["status"] = "fail"
            parsed["verdict"] = "drive reports FAILURE — back up now"
        else:
            parsed["status"] = "unknown"
            parsed["verdict"] = \
                "unknown — no overall verdict in output"
        parsed.setdefault("detail",
                          None if parsed["available"]
                          else (err or out).strip()[:200])
        return parsed
    if nvme or runner is not None:
        try:
            rc, out, err = _proc.run(
                [nvme or "nvme", "smart-log",
                 "-o", "json", dev_path],
                timeout=60, runner=runner)
            data = json.loads(out) if rc == 0 else {}
        except (_proc.ProcError, ValueError):
            data = {}
        return {"device": dev_path,
                "available": bool(data),
                "status": "unknown",
                "detail": None if data else
                "no nvme smart-log data returned",
                "via": "nvme smart-log",
                "raw_fields": sorted(data.keys())[:20],
                "verdict": "unknown — parsed summary "
                           "only; see raw fields",
                "temperature_c": data.get("temperature"),
                "percentage_used":
                    data.get("percentage_used"),
                "available_spare_percent":
                    data.get("avail_spare")}
    return {"device": dev_path, "available": False,
            "status": "unknown",
            "verdict": "unknown — no smartctl/nvme on "
                       "this system (install "
                       "smartmontools via App Center)",
            "detail": "absence of readings is NOT a "
                      "health claim"}
