"""Kernel & driver maintenance inventory (Phase 19).

Read-only inventory: running kernel, installed kernels
(/boot/vmlinuz-*), boot entries for them, loaded module
count, and third-party (out-of-tree) module hints from
dkms status when present. Updates are *detected* via apt
(the Update Center owns installation); this module never
removes the running/working kernel and never auto-installs
drivers. Compatibility warnings are computed from real
inventory (e.g. no alternate kernel installed, DKMS module
without a matching kernel build).
"""

import os
import platform
import re
import shutil
from pathlib import Path

from .tasks import _default_runner


def installed_kernels(boot_dir="/boot"):
    out = []
    base = Path(boot_dir)
    if not base.is_dir():
        return out
    running = platform.release()
    for path in sorted(base.glob("vmlinuz-*")):
        name = path.name
        if any(tag in name for tag in (".dpkg-", ".bak", "~")):
            continue
        version = name.split("vmlinuz-", 1)[1]
        initrd = base / f"initrd.img-{version}"
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        out.append({
            "version": version,
            "path": str(path),
            "initrd_present": initrd.is_file(),
            "size_bytes": size,
            "running": version == running,
        })
    return out


def running_kernel():
    return {"version": platform.release(),
            "machine": platform.machine(),
            "detail": f"uname -r = {platform.release()}"}


def dkms_status(runner=None):
    if not shutil.which("dkms"):
        return {"available": False,
                "detail": "dkms not installed"}
    run = runner or _default_runner
    rc, out, err = run(["dkms", "status"])
    if rc != 0:
        return {"available": False,
                "detail": (err or out)[:300],
                "modules": []}
    modules = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2:
            modules.append({"module_line": line.strip(),
                            "module": parts[0],
                            "version": parts[1] if len(parts) > 1 else "",
                            "kernel": parts[2] if len(parts) > 2 else "",
                            "arch": parts[3] if len(parts) > 3 else ""})
    return {"available": True, "modules": modules,
            "count": len(modules)}


def loaded_module_count():
    try:
        return len(Path("/proc/modules").read_text(
            errors="ignore").splitlines())
    except OSError:
        return None


def driver_inventory():
    """GPU/driver facts via Device Manager when present."""
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_devices import engine as dev  # noqa: PLC0415
        return {"available": True, "gpus": dev.gpus()}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "detail": str(exc),
                "gpus": []}


def available_kernel_updates(runner=None):
    """Read-only apt simulation: newer linux-image packages."""
    if not shutil.which("apt-get"):
        return {"available": False, "updates": [],
                "detail": "apt-get not found"}
    run = runner or _default_runner
    rc, out, err = run(["apt-get", "-s", "upgrade"])
    if rc != 0:
        return {"available": False, "updates": [],
                "detail": (err or out)[:300]}
    updates = []
    capture = False
    for line in out.splitlines():
        if line.startswith("The following packages will be "
                           "upgraded"):
            capture = True
            continue
        if capture:
            if line.startswith("Use 'apt") or not line.strip():
                break
            for token in line.split():
                if token.startswith("linux-image"):
                    updates.append(token)
    return {"available": True, "updates": updates,
            "detail": (f"{len(updates)} kernel package(s) "
                       f"would be upgraded"
                       if updates else
                       "no kernel upgrades pending")}


def compatibility_warnings(kernels=None, dkms=None):
    kernels = installed_kernels() if kernels is None else kernels
    dkms = dkms_status() if dkms is None else dkms
    warnings = []
    running = platform.release()
    if len(kernels) == 1 and kernels and kernels[0]["running"]:
        warnings.append({
            "id": "single-kernel",
            "severity": "warning",
            "detail": "Only the running kernel is installed. "
                      "If a kernel update breaks boot, there "
                      "is no fallback entry — install an "
                      "alternate kernel (linux-image-) or "
                      "keep backups current.",
        })
    for kernel in kernels:
        if not kernel.get("initrd_present"):
            warnings.append({
                "id": "missing-initrd",
                "severity": "critical",
                "detail": f"Kernel {kernel['version']} has "
                          f"no initrd — it will not boot. "
                          f"Reinstall it via the Update "
                          f"Center (apt install --reinstall "
                          f"linux-image-{kernel['version']}).",
            })
    if dkms.get("available"):
        installed_versions = {k["version"] for k in kernels}
        for module in dkms.get("modules", []):
            built_for = module.get("kernel", "")
            if built_for and built_for not in installed_versions:
                warnings.append({
                    "id": "dkms-mismatch",
                    "severity": "warning",
                    "detail": f"Third-party module "
                              f"{module.get('module')} is "
                              f"built for kernel {built_for} "
                              f"which is not installed; "
                              f"rebuild with dkms after a "
                              f"kernel update (dkms autoinstall).",
                })
    if not any(k.get("running") for k in kernels):
        warnings.append({
            "id": "running-not-in-boot",
            "severity": "warning",
            "detail": "The running kernel was not found in "
                      "/boot (live environment?) — inventory "
                      "is partial.",
        })
    return warnings


def overview(runner=None):
    kernels = installed_kernels()
    dkms = dkms_status(runner=runner)
    warnings = compatibility_warnings(kernels, dkms)
    return {
        "running": running_kernel(),
        "installed": kernels,
        "installed_count": len(kernels),
        "dkms": dkms,
        "loaded_modules": loaded_module_count(),
        "drivers": driver_inventory(),
        "kernel_updates": available_kernel_updates(runner=runner),
        "warnings": warnings,
        "policy": ("This module never removes the working "
                   "kernel, never auto-installs drivers, and "
                   "never touches the running kernel. Kernel "
                   "updates install through the Update Center "
                   "with the bootloader keeping the previous "
                   "entry."),
        "detail": f"{len(kernels)} kernel(s) installed, "
                  f"{platform.release()} running",
    }
