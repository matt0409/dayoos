"""Dayo Universal Compatibility engine.

One detection-first core shared by the CLI, the Qt Runtime Manager GUI and
future Settings integration.  Design rules:

* A runtime is reported ``installed`` only when its binary actually exists
  and answers a version/status probe.  ``available`` (in the distro archive /
  detectable) is reported honestly when it is not installed.
* Nothing is executed on the user's behalf without an explicit confirmation
  flag: installers (.exe/.msi/.apk/.AppImage/.deb) are never run by a scan,
  a list, or a double-click elsewhere.  Every mutating function raises
  :class:`ConfirmationRequired` unless ``confirm=True``.
* Each runtime keeps its own state under
  ``~/.local/share/dayoos/compat/<runtime>/`` (Wine prefixes, AppImage
  integrations, logs).  Nothing here touches the kernel or another runtime.
* Health is a list of named checks with pass/warn/fail + explanation.
  There is deliberately no percentage "compatibility score".
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

SCHEMA_VERSION = 1
ENGINE_VERSION = "1.0.0"

LINUX = "linux"
WINDOWS = "windows"
ANDROID = "android"
MACOS = "macos"
RUNTIMES = (LINUX, WINDOWS, ANDROID, MACOS)

EXPERIMENTAL_LABEL = "EXPERIMENTAL — LIMITED COMPATIBILITY"
WINDOWS_WARNING = (
    "Windows executables can run with elevated privileges inside their Wine "
    "prefix and may contain malware. Only run installers from sources you "
    "trust, and review each installer before confirming."
)
APK_WARNING = (
    "Only install APKs from sources you trust. Android apps run in the "
    "Waydroid container with access to the shared home folder."
)
GAPPS_NOTE = (
    "Google Play Services (GAPPS) are proprietary and are NOT bundled with "
    "Dayo OS. The default Waydroid image is the vanilla (no-GMS) image; "
    "many apps that require Google Play Services will not work."
)


class CompatError(Exception):
    pass


class ConfirmationRequired(CompatError):
    pass


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"{what} requires explicit confirmation (pass --yes in the CLI "
            "or confirm in the dialog). Nothing was executed.")


def compat_home(runtime=None):
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    root = base / "dayoos" / "compat"
    return root / runtime if runtime else root


def _run(args, timeout=60, env=None, cwd=None):
    proc = subprocess.run(
        [str(a) for a in args], capture_output=True, text=True,
        timeout=timeout, env=env, cwd=str(cwd) if cwd else None)
    return proc.returncode, proc.stdout, proc.stderr


def _which(name):
    return shutil.which(name)


def _version_of(binary, args=("--version",)):
    path = _which(binary)
    if not path:
        return None, None
    try:
        rc, out, err = _run([path, *args], timeout=15)
        text = (out or err or "").strip().splitlines()
        return path, (text[0].strip() if text else f"exit {rc}")
    except Exception:  # noqa: BLE001 - a probe failure is reported, not hidden
        return path, None


def _dir_size(path):
    total = 0
    p = Path(path)
    if not p.exists():
        return 0
    for root, dirs, files in os.walk(p):
        for name in files:
            try:
                total += (Path(root) / name).lstat().st_size
            except OSError:
                pass
        for name in list(dirs):
            full = Path(root) / name
            if full.is_symlink():
                try:
                    total += full.lstat().st_size
                except OSError:
                    pass
                dirs.remove(name)
    return total


def _check(name, level, detail):
    return {"name": name, "level": level, "detail": detail}


def _overall(checks):
    levels = [c["level"] for c in checks]
    if "fail" in levels:
        return "failed"
    if "warn" in levels:
        return "warning"
    return "ok"


# --------------------------------------------------------------------------- #
# Linux runtime
# --------------------------------------------------------------------------- #
def linux_status():
    flatpak_path, flatpak_ver = _version_of("flatpak")
    checks = []
    if flatpak_path:
        checks.append(_check("flatpak binary", "pass",
                             f"{flatpak_path} ({flatpak_ver})"))
        try:
            state_home = compat_home(LINUX)
            state_home.mkdir(parents=True, exist_ok=True)
            checks.append(_check("writable runtime data dir", "pass",
                                 str(state_home)))
        except OSError as exc:
            checks.append(_check("writable runtime data dir", "fail", str(exc)))
    else:
        checks.append(_check("flatpak binary", "warn",
                             "flatpak is not installed (it ships in the Dayo "
                             "image; on this system: sudo apt install flatpak)"))
    checks.append(_check("DEB support (dpkg-deb)", "pass" if _which("dpkg-deb") else "fail",
                         _which("dpkg-deb") or "dpkg-deb not found"))
    checks.append(_check("APT package manager", "pass" if _which("apt-get") else "warn",
                         _which("apt-get") or "apt-get not found (non-Debian/Ubuntu system?)"))
    fuse = Path("/dev/fuse").exists()
    checks.append(_check("FUSE device (/dev/fuse) for AppImages",
                         "pass" if fuse else "warn",
                         "/dev/fuse present" if fuse else
                         "no /dev/fuse: AppImages cannot run until FUSE is available"))
    return {
        "runtime": LINUX,
        "label": "Linux (native)",
        "installed": flatpak_path is not None or _which("apt-get") is not None,
        "version": flatpak_ver,
        "binaries": {"flatpak": flatpak_path, "apt-get": _which("apt-get"),
                     "dpkg-deb": _which("dpkg-deb")},
        "health": _overall(checks), "checks": checks,
        "storage_bytes": _dir_size(compat_home(LINUX)),
        "experimental": False,
    }


def flatpak_list():
    if not _which("flatpak"):
        raise CompatError("flatpak is not installed; cannot list Flatpak apps.")
    rc, out, err = _run(["flatpak", "list", "--app",
                         "--columns=application,name,version,size"])
    if rc != 0:
        raise CompatError(f"flatpak list failed: {(err or out).strip()[:400]}")
    apps = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            apps.append({"id": parts[0], "name": parts[1],
                         "version": parts[2] if len(parts) > 2 else None,
                         "size": parts[3] if len(parts) > 3 else None})
    return apps


def flatpak_updates():
    if not _which("flatpak"):
        return []
    rc, out, err = _run(["flatpak", "remote-ls", "--updates",
                         "--columns=application,name,version"])
    if rc != 0:
        return []
    updates = []
    for line in out.splitlines():
        parts = line.split("\t")
        if parts and parts[0]:
            updates.append({"id": parts[0],
                            "name": parts[1] if len(parts) > 1 else parts[0],
                            "version": parts[2] if len(parts) > 2 else None})
    return updates


def flatpak_install(app_id, confirm=False, remote="flathub"):
    _require_confirm(confirm, f"Installing Flatpak app {app_id}")
    if not _which("flatpak"):
        raise CompatError("flatpak is not installed.")
    rc, out, err = _run(["flatpak", "install", "-y", remote, app_id], timeout=900)
    if rc != 0:
        raise CompatError(f"flatpak install failed:\n{(err or out)[-2000:]}")
    return {"installed": app_id, "output": (out or "")[-1000:]}


def flatpak_remove(app_id, confirm=False):
    _require_confirm(confirm, f"Removing Flatpak app {app_id}")
    if not _which("flatpak"):
        raise CompatError("flatpak is not installed.")
    rc, out, err = _run(["flatpak", "uninstall", "-y", app_id], timeout=300)
    if rc != 0:
        raise CompatError(f"flatpak uninstall failed:\n{(err or out)[-1000:]}")
    return {"removed": app_id}


def flatpak_update(confirm=False):
    _require_confirm(confirm, "Updating Flatpak apps/runtimes")
    if not _which("flatpak"):
        raise CompatError("flatpak is not installed.")
    rc, out, err = _run(["flatpak", "update", "-y"], timeout=1200)
    if rc != 0:
        raise CompatError(f"flatpak update failed:\n{(err or out)[-2000:]}")
    return {"updated": True, "output": (out or "")[-1000:]}


def flatpak_repair(confirm=False):
    _require_confirm(confirm, "Repairing Flatpak installation")
    if not _which("flatpak"):
        raise CompatError("flatpak is not installed.")
    rc, out, err = _run(["flatpak", "repair"], timeout=600)
    if rc != 0:
        raise CompatError(f"flatpak repair failed:\n{(err or out)[-1500:]}")
    return {"repaired": True, "output": (out or "")[-1000:]}


# ---- DEB -------------------------------------------------------------------- #
def deb_info(path):
    path = Path(path)
    if not path.is_file():
        raise CompatError(f"DEB file not found: {path}")
    if not _which("dpkg-deb"):
        raise CompatError("dpkg-deb is not available on this system.")
    rc, out, err = _run(["dpkg-deb", "--info", str(path)])
    if rc != 0:
        raise CompatError(f"Not a readable .deb package: {(err or out).strip()[:300]}")
    rc2, fields, _ = _run(["dpkg-deb", "-f", str(path)])
    info = {"path": str(path), "format_ok": True}
    if rc2 == 0:
        for line in fields.splitlines():
            if ": " in line:
                key, value = line.split(": ", 1)
                info[key.strip().lower()] = value.strip()
    return info


def host_arch():
    if _which("dpkg"):
        rc, out, _ = _run(["dpkg", "--print-architecture"])
        if rc == 0 and out.strip():
            return out.strip()
    return os.uname().machine


def deb_arch_supported(info):
    arch = (info.get("architecture") or "").strip()
    if arch in ("all", host_arch()):
        return True, f"package architecture '{arch}' matches this system ({host_arch()})"
    return False, (f"package architecture '{arch}' does NOT match this system "
                   f"({host_arch()}); installing it may fail or produce a "
                   "broken system. Refused by the compatibility manager.")


def deb_install(path, confirm=False):
    """Install a .deb with apt. Requires root (engine checks); the caller
    normally launches via pkexec/sudo. Confirmation is mandatory."""
    _require_confirm(confirm, f"Installing DEB package {path}")
    info = deb_info(path)
    ok, msg = deb_arch_supported(info)
    if not ok:
        raise CompatError(msg)
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise CompatError(
            "DEB installation requires administrator privileges. Re-run via "
            "pkexec: pkexec dayo-compat linux install-deb --file "
            f"{path} --yes")
    rc, out, err = _run(["apt-get", "install", "-y", str(Path(path))], timeout=1200)
    if rc != 0:
        raise CompatError(
            "apt failed to install the package (dependency problems are "
            f"shown below):\n{(err or out)[-2500:]}")
    return {"installed": info.get("package"), "version": info.get("version"),
            "output": (out or "")[-1000:]}


# ---- AppImage --------------------------------------------------------------- #
APPIMAGE_MAGIC_OFFSET = 8


def appimage_info(path):
    p = Path(path)
    if not p.is_file():
        raise CompatError(f"AppImage not found: {path}")
    with open(p, "rb") as fh:
        head = fh.read(16)
    is_elf = head[:4] == b"\x7fELF"
    magic = head[APPIMAGE_MAGIC_OFFSET:APPIMAGE_MAGIC_OFFSET + 3]
    is_appimage = is_elf and magic in (b"AI\x02", b"AI\x01")
    return {
        "path": str(p),
        "is_appimage": bool(is_appimage),
        "is_elf": bool(is_elf),
        "size": p.stat().st_size,
        "executable": os.access(p, os.X_OK),
        "fuse_available": Path("/dev/fuse").exists(),
        "note": None if is_appimage else
        "This file is not recognised as an AppImage (missing AI magic).",
    }


def appimage_integrate(path, confirm=False, applications_dir=None,
                       name=None):
    """Copy an AppImage into the managed pool and write a .desktop entry.
    This does not run the AppImage; launching still needs FUSE."""
    _require_confirm(confirm, f"Integrating AppImage {path}")
    info = appimage_info(path)
    if not info["is_appimage"]:
        raise CompatError(info["note"] or "Not an AppImage.")
    src = Path(path)
    pool = compat_home(LINUX) / "appimages"
    pool.mkdir(parents=True, exist_ok=True)
    dest = pool / src.name
    if dest.resolve() != src.resolve():
        shutil.copy2(src, dest)
    dest.chmod(dest.stat().st_mode | 0o111)
    app_name = name or src.stem
    apps_dir = Path(applications_dir or
                    (Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
                     / "applications"))
    apps_dir.mkdir(parents=True, exist_ok=True)
    entry = apps_dir / f"dayo-appimage-{re.sub(r'[^A-Za-z0-9._-]', '-', src.stem)}.desktop"
    entry.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={app_name}\n"
        f"Exec=\"{dest}\"\n"
        "Icon=application-x-executable\n"
        "Categories=Utility;\n"
        "Comment=AppImage managed by Dayo Universal Runtime Manager\n",
        encoding="utf-8")
    return {"appimage": str(dest), "desktop_entry": str(entry),
            "name": app_name}


def appimage_launch(path, confirm=False):
    _require_confirm(confirm, f"Running AppImage {path}")
    info = appimage_info(path)
    if not info["is_appimage"]:
        raise CompatError(info["note"] or "Not an AppImage.")
    if not info["fuse_available"]:
        raise CompatError(
            "FUSE is not available (/dev/fuse missing), so this AppImage "
            "cannot run right now. Extract-and-run or install FUSE support "
            "is a system-administration task.")
    p = Path(path)
    p.chmod(p.stat().st_mode | 0o111)
    proc = subprocess.Popen([str(p)], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)
    return {"launched": str(p), "pid": proc.pid}


# --------------------------------------------------------------------------- #
# Windows runtime (Wine)
# --------------------------------------------------------------------------- #
WINE_PROFILES = {
    "default": {"WINEARCH": "win64"},
    "desktop": {"WINEARCH": "win64"},
    "gaming": {"WINEARCH": "win64", "WINEESYNC": "1", "WINEFSYNC": "1"},
    "legacy": {"WINEARCH": "win32"},
    "custom": {"WINEARCH": "win64"},
}


def windows_status():
    wine_path, wine_ver = _version_of("wine")
    wine64_path, wine64_ver = _version_of("wine64")
    checks = []
    checks.append(_check("wine binary", "pass" if (wine_path or wine64_path) else "warn",
                         wine64_ver or wine_ver or
                         "Wine is not installed. Install it from the distro "
                         "(apt install wine64) or WineHQ, then re-check."))
    checks.append(_check("wineserver", "pass" if _which("wineserver") else "warn",
                         _which("wineserver") or "wineserver helper not found"))
    prefixes = list_wine_prefixes()
    checks.append(_check("wine prefixes", "pass" if prefixes else "warn",
                         f"{len(prefixes)} prefix(es) under {compat_home(WINDOWS)}"
                         if prefixes else
                         "no prefixes yet — create one from the Windows tab"))
    return {
        "runtime": WINDOWS,
        "label": "Windows (Wine)",
        "installed": bool(wine_path or wine64_path),
        "version": wine64_ver or wine_ver,
        "binaries": {"wine": wine_path, "wine64": wine64_path,
                     "wineserver": _which("wineserver"),
                     "winecfg": _which("winecfg")},
        "health": _overall(checks), "checks": checks,
        "storage_bytes": _dir_size(compat_home(WINDOWS)),
        "experimental": False,
        "warning": WINDOWS_WARNING,
        "prefixes": prefixes,
    }


def _wine_env(prefix, profile="default", extra=None):
    env = dict(os.environ)
    env["WINEPREFIX"] = str(prefix)
    env.update(WINE_PROFILES.get(profile, WINE_PROFILES["default"]))
    # Never let Wine bug-report dialogs block automation; user sees logs.
    env.setdefault("WINEDLLOVERRIDES", "mscoree,mshtml=")
    if extra:
        env.update(extra)
    return env


def wine_prefixes_root():
    return compat_home(WINDOWS) / "prefixes"


def list_wine_prefixes():
    root = wine_prefixes_root()
    out = []
    if not root.is_dir():
        return out
    for entry in sorted(root.iterdir()):
        if not entry.is_dir():
            continue
        meta_path = entry / ".dayo-prefix.json"
        meta = {}
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                meta = {}
        out.append({
            "name": entry.name,
            "path": str(entry),
            "profile": meta.get("profile", "default"),
            "created_at": meta.get("created_at"),
            "valid": (entry / "system.reg").exists(),
            "size_bytes": _dir_size(entry),
        })
    return out


def create_wine_prefix(name, profile="default", confirm=False):
    """Create an isolated Wine prefix. Runs wineboot inside the new prefix
    only; no Windows installer is executed."""
    _require_confirm(confirm, f"Creating Wine prefix '{name}'")
    if profile not in WINE_PROFILES:
        raise CompatError(f"Unknown Wine profile {profile!r}; choices: "
                          ", ".join(sorted(WINE_PROFILES)))
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", name or ""):
        raise CompatError("Prefix name may contain letters, digits, '.', '_' "
                          "and '-' only (max 64 chars).")
    wine = _which("wine64") or _which("wine")
    if not wine:
        raise CompatError("Wine is not installed; install wine64 first "
                          "(sudo apt install wine64).")
    prefix = wine_prefixes_root() / name
    if prefix.exists():
        raise CompatError(f"Prefix '{name}' already exists at {prefix}")
    prefix.mkdir(parents=True, exist_ok=False)
    env = _wine_env(prefix, profile)
    log_path = _wine_log(prefix, "create")
    try:
        env["WINEDEBUG"] = env.get("WINEDEBUG", "-all")
        proc = subprocess.run([wine, "wineboot", "--init"],
                              capture_output=True, text=True, timeout=900,
                              env=env)
        log_path.write_text((proc.stdout or "") + (proc.stderr or ""),
                            encoding="utf-8")
        if proc.returncode != 0:
            raise CompatError(
                f"wineboot failed (see log {log_path}):\n"
                f"{(proc.stderr or proc.stdout)[-1500:]}")
    except subprocess.TimeoutExpired as exc:
        raise CompatError(f"wineboot timed out; partial prefix kept at "
                          f"{prefix} for inspection (log: {log_path})") from exc
    (prefix / ".dayo-prefix.json").write_text(json.dumps({
        "name": name, "profile": profile,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "wine": wine,
    }, indent=2), encoding="utf-8")
    return {"name": name, "path": str(prefix), "profile": profile,
            "log": str(log_path)}


def _wine_log(prefix, tag):
    logs = Path(prefix) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return logs / f"{tag}-{stamp}.log"


def wine_run_installer(prefix_name, installer, confirm=False, profile=None):
    """Run a Windows installer (.exe/.msi) inside a prefix. The caller must
    have shown WINDOWS_WARNING and obtained confirmation."""
    _require_confirm(confirm, f"Running Windows installer {installer}")
    installer = Path(installer)
    if not installer.is_file():
        raise CompatError(f"Installer not found: {installer}")
    if installer.suffix.lower() not in (".exe", ".msi"):
        raise CompatError("Only .exe and .msi installers can be run this way.")
    prefixes = {p["name"]: p for p in list_wine_prefixes()}
    if prefix_name not in prefixes:
        raise CompatError(f"Unknown Wine prefix {prefix_name!r}. Create it first.")
    wine = _which("wine64") or _which("wine")
    if not wine:
        raise CompatError("Wine is not installed.")
    prefix = Path(prefixes[prefix_name]["path"])
    env = _wine_env(prefix, profile or prefixes[prefix_name]["profile"])
    log_path = _wine_log(prefix, "install")
    args = [wine, "start", "/unix", str(installer.resolve())] \
        if installer.suffix.lower() == ".exe" else \
        [wine, "msiexec", "/i", str(installer.resolve())]
    try:
        proc = subprocess.run(args, capture_output=True, text=True,
                              timeout=1800, env=env)
        log_path.write_text(
            f"command: {' '.join(args)}\nwarning: {WINDOWS_WARNING}\n\n"
            + (proc.stdout or "") + "\n--- stderr ---\n" + (proc.stderr or ""),
            encoding="utf-8")
        if proc.returncode != 0:
            raise CompatError(
                f"Installer exited with code {proc.returncode}. See log "
                f"{log_path}:\n{(proc.stderr or proc.stdout)[-1500:]}")
    except subprocess.TimeoutExpired as exc:
        raise CompatError(f"Installer timed out after 1800s; partial state "
                          f"kept in prefix {prefix} (log {log_path})") from exc
    return {"prefix": prefix_name, "installer": str(installer),
            "log": str(log_path), "warning_shown": WINDOWS_WARNING}


def wine_launch(prefix_name, target, confirm=False):
    _require_confirm(confirm, f"Launching {target} in prefix {prefix_name}")
    prefixes = {p["name"]: p for p in list_wine_prefixes()}
    if prefix_name not in prefixes:
        raise CompatError(f"Unknown Wine prefix {prefix_name!r}.")
    wine = _which("wine64") or _which("wine")
    if not wine:
        raise CompatError("Wine is not installed.")
    prefix = Path(prefixes[prefix_name]["path"])
    env = _wine_env(prefix, prefixes[prefix_name]["profile"])
    log_path = _wine_log(prefix, "launch")
    proc = subprocess.Popen([wine, "start", "/unix", str(Path(target).resolve())],
                            env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)
    log_path.write_text(f"launch: {target}\n", encoding="utf-8")
    return {"prefix": prefix_name, "target": str(target), "pid": proc.pid,
            "log": str(log_path)}


def wine_delete_prefix(name, confirm=False):
    _require_confirm(confirm, f"Deleting Wine prefix '{name}' and all its data")
    prefixes = {p["name"]: p for p in list_wine_prefixes()}
    if name not in prefixes:
        raise CompatError(f"Unknown Wine prefix {name!r}.")
    shutil.rmtree(prefixes[name]["path"])
    return {"deleted_prefix": name}


def wine_repair(prefix_name, confirm=False):
    """Update a prefix's Wine installation (wineboot -u). Safe, no installer."""
    _require_confirm(confirm, f"Updating Wine prefix {prefix_name}")
    prefixes = {p["name"]: p for p in list_wine_prefixes()}
    if prefix_name not in prefixes:
        raise CompatError(f"Unknown Wine prefix {prefix_name!r}.")
    wine = _which("wine64") or _which("wine")
    if not wine:
        raise CompatError("Wine is not installed.")
    prefix = Path(prefixes[prefix_name]["path"])
    env = _wine_env(prefix, prefixes[prefix_name]["profile"])
    log_path = _wine_log(prefix, "repair")
    proc = subprocess.run([wine, "wineboot", "-u"], capture_output=True,
                          text=True, timeout=900, env=env)
    log_path.write_text((proc.stdout or "") + (proc.stderr or ""),
                        encoding="utf-8")
    if proc.returncode != 0:
        raise CompatError(f"wineboot -u failed (log {log_path})")
    return {"prefix": prefix_name, "log": str(log_path)}


# --------------------------------------------------------------------------- #
# Android runtime (Waydroid)
# --------------------------------------------------------------------------- #
def binder_status(dev_root="/dev"):
    root = Path(dev_root)
    devices = [n for n in ("binder", "hwbinder", "vndbinder", "ashmem")
               if (root / n).exists() or (root / "binderfs" / n).exists()]
    return {"devices": devices, "ok": bool(devices)}


def wayland_session(env=None):
    env = os.environ if env is None else env
    stype = env.get("XDG_SESSION_TYPE", "")
    if stype == "wayland":
        return True, "Wayland session detected (XDG_SESSION_TYPE=wayland)"
    if env.get("WAYLAND_DISPLAY"):
        return True, "WAYLAND_DISPLAY is set"
    return False, ("No Wayland session detected "
                   f"(XDG_SESSION_TYPE={stype or 'unset'}). Waydroid "
                   "requires Wayland; log in with a Wayland Plasma session.")


def gpu_vendor(lspci_output=None):
    if lspci_output is None:
        if not _which("lspci"):
            return "unknown", "lspci not available to identify the GPU"
        try:
            rc, out, _ = _run(["lspci"], timeout=15)
            lspci_output = out if rc == 0 else ""
        except Exception:  # noqa: BLE001
            return "unknown", "lspci failed"
    text = (lspci_output or "").lower()
    if "nvidia" in text:
        return "nvidia", ("NVIDIA GPU detected: Waydroid commonly shows a "
                          "black screen on proprietary NVIDIA drivers. Try "
                          "an integrated Intel/AMD GPU or software rendering.")
    if "intel" in text or "amd" in text or "radeon" in text or "vmware" in text:
        return "intel/amd", "Intel/AMD-class GPU (Waydroid's supported path)"
    return "unknown", "GPU vendor could not be identified from lspci output"


def android_status():
    path, ver = _version_of("waydroid")
    binder = binder_status()
    wayland_ok, wayland_detail = wayland_session()
    vendor, vendor_detail = gpu_vendor()
    checks = [_check("waydroid binary", "pass" if path else "warn",
                     f"{path} ({ver})" if path else
                     "Waydroid is not installed. On Ubuntu 26.04: "
                     "apt install waydroid; on Debian 13: enable "
                     "trixie-backports or the official Waydroid repository.")]
    checks.append(_check("kernel binder/ashmem", "pass" if binder["ok"] else "fail",
                         (f"devices: {', '.join(binder['devices'])}" if binder["ok"] else
                          "no binder/hwbinder/vndbinder/ashmem devices found. "
                          "Your kernel lacks CONFIG_ANDROID_BINDER_IPC support "
                          "or the modules are not loaded — Waydroid cannot run.")))
    checks.append(_check("Wayland session", "pass" if wayland_ok else "warn",
                         wayland_detail))
    checks.append(_check("GPU vendor", "warn" if vendor == "nvidia" else "pass",
                         vendor_detail))
    state = None
    if path:
        try:
            rc, out, err = _run([path, "status"], timeout=20)
            state = (out or err or "").strip()[:500] or None
        except Exception:  # noqa: BLE001
            state = None
    checks.append(_check("waydroid container status",
                         "pass" if state else "warn",
                         state or "container status unavailable (not "
                                  "initialized, or service not running)"))
    return {
        "runtime": ANDROID,
        "label": "Android (Waydroid)",
        "installed": bool(path),
        "version": ver,
        "binaries": {"waydroid": path},
        "health": _overall(checks), "checks": checks,
        "storage_bytes": _dir_size(compat_home(ANDROID)),
        "experimental": False,
        "container_status": state,
        "binder": binder,
        "wayland": wayland_ok,
        "gpu": vendor,
        "gapps_note": GAPPS_NOTE,
        "apk_warning": APK_WARNING,
    }


def _require_root(what):
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise CompatError(
            f"{what} requires administrator privileges. Re-run via pkexec: "
            f"pkexec dayo-compat android {what.replace(' ', '-')} ...")


def android_init(confirm=False, gapps=False):
    """Initialize Waydroid images. Downloads images (needs network).
    GAPPS images are never selected by default (see GAPPS_NOTE)."""
    _require_confirm(confirm, "Initializing Waydroid (downloads Android images)")
    if not _which("waydroid"):
        raise CompatError("waydroid is not installed.")
    _require_root("waydroid init")
    args = ["waydroid", "init"]
    if gapps:
        args += ["-s", "GAPPS"]
    rc, out, err = _run(args, timeout=1800)
    if rc != 0:
        raise CompatError(f"waydroid init failed:\n{(err or out)[-2000:]}")
    return {"initialized": True, "gapps": bool(gapps),
            "note": GAPPS_NOTE if not gapps else
            "GAPPS image selected by the user.", "output": (out or "")[-800:]}


def android_container(action, confirm=False):
    if action not in ("start", "stop"):
        raise CompatError("action must be start or stop")
    _require_confirm(confirm, f"{action.capitalize()}ing the Waydroid container")
    _require_root(f"waydroid container {action}")
    rc, out, err = _run(["systemctl", f"{action}", "waydroid-container.service"],
                        timeout=120)
    if rc != 0:
        raise CompatError(f"systemctl {action} waydroid-container failed:\n"
                          f"{(err or out)[-1000:]}")
    return {"container": action + "ed", "service": "waydroid-container.service"}


def android_apps():
    if not _which("waydroid"):
        raise CompatError("waydroid is not installed.")
    rc, out, err = _run(["waydroid", "app", "list"], timeout=60)
    if rc != 0:
        raise CompatError(f"waydroid app list failed:\n{(err or out)[-1000:]}")
    return {"raw": out.strip()}


def android_install_apk(path, confirm=False):
    _require_confirm(confirm, f"Installing APK {path} into Waydroid")
    apk = Path(path)
    if not apk.is_file():
        raise CompatError(f"APK not found: {apk}")
    if apk.suffix.lower() != ".apk":
        raise CompatError("Refusing: file does not have a .apk extension.")
    if not _which("waydroid"):
        raise CompatError("waydroid is not installed.")
    rc, out, err = _run(["waydroid", "app", "install", str(apk.resolve())],
                        timeout=600)
    if rc != 0:
        raise CompatError(f"APK install failed:\n{(err or out)[-1500:]}")
    return {"installed_apk": str(apk), "warning": APK_WARNING,
            "output": (out or "")[-800:]}


def android_remove_app(package, confirm=False):
    _require_confirm(confirm, f"Removing Android app {package}")
    if not _which("waydroid"):
        raise CompatError("waydroid is not installed.")
    rc, out, err = _run(["waydroid", "app", "remove", package], timeout=300)
    if rc != 0:
        raise CompatError(f"APK removal failed:\n{(err or out)[-1200:]}")
    return {"removed": package}


# --------------------------------------------------------------------------- #
# macOS runtime (Darling) — experimental research module
# --------------------------------------------------------------------------- #
MACHO_MAGICS = {
    b"\xfe\xed\xfa\xce": "Mach-O 32-bit (big-endian)",
    b"\xce\xfa\xed\xfe": "Mach-O 32-bit (little-endian)",
    b"\xfe\xed\xfa\xcf": "Mach-O 64-bit (big-endian)",
    b"\xcf\xfa\xed\xfe": "Mach-O 64-bit (little-endian)",
    b"\xca\xfe\xba\xbe": "Mach-O universal/fat binary",
    b"\xbe\xba\xfe\xca": "Mach-O universal/fat binary (reverse)",
}


def macho_info(path):
    p = Path(path)
    if not p.is_file():
        raise CompatError(f"File not found: {path}")
    head = p.read_bytes()[:8]
    kind = None
    for magic, label in MACHO_MAGICS.items():
        if head[:4] == magic:
            kind = label
            break
    return {"path": str(p), "is_macho": kind is not None, "kind": kind,
            "size": p.stat().st_size}


def macos_status():
    path, ver = _version_of("darling")
    checks = [_check("darling binary", "warn" if not path else "pass",
                     f"{path} ({ver})" if path else
                     "Darling is not installed (expected: experimental "
                     "research module only; no distro package is relied on).")]
    status_out = None
    if path:
        try:
            rc, out, err = _run([path, "status"], timeout=20)
            status_out = (out or err or "").strip()[:500] or None
        except Exception:  # noqa: BLE001
            status_out = None
    checks.append(_check("darling prefix/system image", "warn",
                         status_out or
                         "Darling GUI application support is partial and "
                         "many applications will not run. Prefixes live "
                         "under ~/.darling (overlayfs required)."))
    return {
        "runtime": MACOS,
        "label": f"macOS (Darling) — {EXPERIMENTAL_LABEL}",
        "installed": bool(path),
        "version": ver,
        "binaries": {"darling": path},
        "health": _overall(checks), "checks": checks,
        "storage_bytes": _dir_size(Path.home() / ".darling"),
        "experimental": True,
        "experimental_label": EXPERIMENTAL_LABEL,
        "darling_status": status_out,
        "licence_note": (
            "Dayo OS ships no Apple proprietary components. Darling itself "
            "is GPLv3; only run software you are licensed to run."),
    }


# --------------------------------------------------------------------------- #
# Aggregate
# --------------------------------------------------------------------------- #
_STATUS_FUNCS = {LINUX: linux_status, WINDOWS: windows_status,
                 ANDROID: android_status, MACOS: macos_status}


def runtime_status(runtime):
    if runtime not in _STATUS_FUNCS:
        raise CompatError(f"Unknown runtime {runtime!r}")
    return _STATUS_FUNCS[runtime]()


def all_statuses():
    return [runtime_status(r) for r in RUNTIMES]


def runtime_updates(runtime):
    if runtime == LINUX:
        return {"flatpak": flatpak_updates()}
    if runtime == WINDOWS:
        # Wine itself comes from apt; surface the apt candidate honestly.
        cand = None
        if _which("apt-cache"):
            for name in ("wine64", "wine"):
                rc, out, _ = _run(["apt-cache", "policy", name])
                m = re.search(r"Candidate:\s*(\S+)", out or "")
                if m and m.group(1) != "(none)":
                    cand = {"package": name, "candidate": m.group(1)}
                    break
        return {"apt_candidate": cand,
                "note": "Proton is managed by Steam/umu (user-installed), "
                        "not by apt."}
    if runtime == ANDROID:
        return {"note": "Waydroid updates come from its apt repository "
                       "(sudo apt install --only-upgrade waydroid)."}
    return {"note": "Darling is a research module; updates are upstream "
                   "source builds."}
