"""Graphics & Vulkan analysis for Dayo Gaming (Phase 18).

Reports only what is detected: GPU(s) via the Phase 9 Device
Manager engine, Vulkan ICDs on disk, `vulkaninfo` output when
the tool exists, OpenGL renderer via `glxinfo`/Device Manager,
and missing-package analysis against the real dpkg database.
Driver installation is *guidance only* (Device Manager owns
driver actions; nothing installs automatically here).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

_ICD_VENDORS = (
    ("intel", "Intel (Mesa ANV)"),
    ("radeon", "AMD (Mesa RADV)"),
    ("amd", "AMD"),
    ("nvidia", "NVIDIA"),
    ("lvp", "Software rasterizer (llvmpipe)"),
    ("virtio", "VirtIO GPU"),
    ("asahi", "Asahi"),
    ("broadcom", "Broadcom (V3DV)"),
)


def _devices():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_devices import engine as dev  # noqa: PLC0415
    return dev


def gpu_summary():
    try:
        gpus = _devices().gpus()
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "gpus": [],
                "detail": f"Device Manager unavailable: {exc}"}
    rows = []
    for gpu in gpus:
        rows.append({
            "name": gpu.get("name") or "GPU",
            "vendor": gpu.get("vendor", ""),
            "renderer": gpu.get("renderer", ""),
            "driver": gpu.get("driver", ""),
        })
    return {"available": bool(rows), "gpus": rows,
            "detail": (f"{len(rows)} GPU(s) detected" if rows
                       else "no GPU detected by Device Manager")}


def installed_packages(runner=None):
    """Real installed package names via dpkg-query (injected-safe)."""
    run = runner or subprocess.run
    try:
        proc = run(["dpkg-query", "-W", "-f=${Package}\n"],
                   capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    return {line.strip() for line in (proc.stdout or "").splitlines()
            if line.strip()}


def parse_vulkaninfo_summary(text):
    """Parse `vulkaninfo --summary` (pipe-separated key=value)."""
    info = {"devices": [], "api_version": "", "warnings": []}
    for line in (text or "").splitlines():
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key == "apiVersion":
            info["api_version"] = value
        elif key == "deviceName":
            info["devices"].append(value)
        elif key == "driverInfo" and info["devices"]:
            info["devices"][-1] += f" ({value})"
        elif key == "WARNING":
            info["warnings"].append(value)
    return info


def vulkaninfo(runner=None):
    binary = shutil.which("vulkaninfo")
    if not binary:
        return {"available": False, "detail":
                "vulkaninfo not installed (package: vulkan-tools)"}
    run = runner or subprocess.run
    try:
        proc = run([binary, "--summary"], capture_output=True,
                   text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False,
                "detail": f"vulkaninfo failed: {exc}"}
    if proc.returncode != 0:
        return {"available": False,
                "detail": "vulkaninfo exited non-zero: "
                          + (proc.stderr or "").strip()[:200]}
    parsed = parse_vulkaninfo_summary(proc.stdout)
    return {"available": True, "binary": binary, **parsed,
            "detail": f"{len(parsed['devices'])} Vulkan device(s)"}


def parse_glxinfo(text):
    info = {}
    for line in (text or "").splitlines():
        for key in ("OpenGL vendor string", "OpenGL renderer string",
                    "OpenGL version", "Mesa version"):
            if line.strip().startswith(key + ":"):
                info[key.split()[-2] if "version" in key else key] = \
                    line.split(":", 1)[1].strip()
    return info


def opengl_info(runner=None):
    binary = shutil.which("glxinfo")
    if not binary:
        return {"available": False,
                "detail": "glxinfo not installed "
                          "(package: mesa-utils)"}
    run = runner or subprocess.run
    try:
        proc = run([binary], capture_output=True, text=True,
                   timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False,
                "detail": f"glxinfo failed: {exc}"}
    if proc.returncode != 0:
        return {"available": False,
                "detail": "glxinfo exited non-zero"}
    return {"available": True, "binary": binary,
            **parse_glxinfo(proc.stdout)}


def scan_icds(icd_dir="/usr/share/vulkan/icd.d"):
    """Vulkan ICD manifests on disk → vendor-labeled entries."""
    out = []
    base = Path(icd_dir)
    if not base.is_dir():
        return out
    for manifest in sorted(base.glob("*.json")):
        vendor = "Unknown"
        low = manifest.name.lower()
        for hint, label in _ICD_VENDORS:
            if hint in low:
                vendor = label
                break
        library = ""
        try:
            data = json.loads(manifest.read_text(errors="ignore"))
            library = ((data.get("ICD") or {}).get("library_path")
                       or "")
        except Exception:  # noqa: BLE001
            pass
        out.append({
            "file": manifest.name,
            "vendor": vendor,
            "library": library,
            "library_exists": bool(library) and Path(library).is_file(),
            "software": vendor.startswith("Software"),
        })
    return out


# Packages whose absence breaks Vulkan gaming per vendor.
_VULKAN_PACKAGES = {
    "amd": ["mesa-vulkan-drivers"],
    "intel": ["mesa-vulkan-drivers", "libvulkan1"],
    "nvidia": [],  # proprietary stack; guidance only (see below)
    "unknown": ["libvulkan1", "mesa-vulkan-drivers"],
}


def _vendor_key(gpu):
    text = f"{gpu.get('name', '')} {gpu.get('vendor', '')}".lower()
    if "nvidia" in text or "geforce" in text:
        return "nvidia"
    if "amd" in text or "radeon" in text:
        return "amd"
    if "intel" in text:
        return "intel"
    return "unknown"


def missing_dependencies(installed=None):
    """Per-GPU missing Vulkan/runtime packages (real dpkg data)."""
    installed = installed if installed is not None \
        else installed_packages()
    summary = gpu_summary()
    icds = scan_icds()
    report = []
    for gpu in summary["gpus"]:
        vendor = _vendor_key(gpu)
        needed = _VULKAN_PACKAGES.get(vendor, [])
        missing = [p for p in needed if p not in installed]
        entry = {
            "gpu": gpu["name"], "vendor": vendor,
            "missing": missing,
            "has_vulkan_icd": any(
                vendor in icd["vendor"].lower()
                or vendor in icd["file"].lower() for icd in icds),
            "guidance": "",
        }
        if vendor == "nvidia":
            entry["guidance"] = (
                "NVIDIA: use the Device Manager's driver guidance "
                "(proprietary driver). Never install a mismatched "
                "driver blindly; the running kernel and driver "
                "version must agree.")
        elif missing:
            entry["guidance"] = (
                "Install the missing package(s) from the App "
                "Center/apt, then restart graphical apps: "
                + ", ".join(missing))
        else:
            entry["guidance"] = "Vulkan packages present."
        report.append(entry)
    if not summary["gpus"]:
        missing = [p for p in _VULKAN_PACKAGES["unknown"]
                   if p not in installed]
        report.append({
            "gpu": None, "vendor": "unknown", "missing": missing,
            "has_vulkan_icd": bool(icds),
            "guidance": ("No GPU detected; showing baseline "
                         "Vulkan packages." if missing else
                         "Baseline Vulkan packages present.")})
    return report


def graphics_report(installed=None, icd_dir="/usr/share/vulkan/icd.d"):
    icds = scan_icds(icd_dir)
    software_only = bool(icds) and all(i["software"] for i in icds)
    return {
        "gpus": gpu_summary(),
        "vulkaninfo": vulkaninfo(),
        "opengl": opengl_info(),
        "icds": icds,
        "icd_count": len(icds),
        "software_rendering_only": software_only,
        "missing_dependencies": missing_dependencies(installed),
        "notes": (
            ["Only software Vulkan (llvmpipe) ICDs found — "
             "gaming will be very slow until a hardware driver "
             "is installed."]
            if software_only else []),
    }
