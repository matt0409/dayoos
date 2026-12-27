"""Screen reader integration — Orca/AT-SPI (Phase 22 §4).

Dayo integrates the native Linux screen reader stack:
Orca (orca.gnome.org) speaking via AT-SPI2. Enable/
disable launches or stops Orca as the user (never as a
hidden background service) and manages the XDG autostart
entry when the user opts into "start at login". Status
reports real detection: orca binary, AT-SPI bus launcher
presence, session bus environment. Universal compatibility
is NOT claimed — announcements depend on each app's
AT-SPI support (Qt/GTK apps instrumented properly work;
custom-drawn widgets may not).
"""

import os
import shutil
import subprocess
from pathlib import Path

from . import audit, config as _cfg

AUTOSTART_NAME = "dayo-orca-autostart.desktop"


class ScreenReaderError(Exception):
    pass


def _which(name):
    return shutil.which(name)


def autostart_path(config_home=None):
    base = Path(config_home) if config_home else \
        Path.home() / ".config"
    return base / "autostart" / AUTOSTART_NAME


def status(config_home=None):
    orca = _which("orca")
    atspi_launcher = Path(
        "/usr/libexec/at-spi-bus-launcher")
    version = None
    if orca:
        try:
            proc = subprocess.run(
                [orca, "--version"], capture_output=True,
                text=True, timeout=10)
            version = (proc.stdout or proc.stderr) \
                .strip().splitlines()[0][:80] \
                if (proc.stdout or proc.stderr) else None
        except (OSError, subprocess.SubprocessError):
            version = None
    state = _cfg.load_state()
    return {
        "orca_present": bool(orca),
        "orca_path": orca,
        "orca_version": version,
        "atspi_bus_launcher_present":
            atspi_launcher.is_file(),
        "session_bus": bool(os.environ.get(
            "DBUS_SESSION_BUS_ADDRESS")),
        "autostart_enabled": autostart_path(
            config_home).is_file(),
        "autostart_pref": bool(state.get(
            "screen_reader_autostart")),
        "detail": ("Orca not installed — install via App "
                   "Center (package: orca, brings AT-SPI2)"
                   if not orca else
                   "Orca detected. Announcements cover "
                   "AT-SPI-instrumented apps (GTK/Qt with "
                   "accessibility bridges); universal "
                   "coverage is not claimed."),
    }


def _popen(argv):
    return subprocess.Popen(
        argv, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True)


def enable(autostart=False, config_home=None, popen=None):
    """Start Orca now (user action) and optionally write
    the login autostart entry."""
    orca = _which("orca")
    if not orca:
        raise ScreenReaderError(
            "Orca is not installed (package: orca) — "
            "install it via App Center, then enable")
    launch = popen or _popen
    proc = launch([orca])
    audit.record("screenreader.enabled",
                 f"pid {getattr(proc, 'pid', '?')}")
    result = {"enabled": True,
              "pid": getattr(proc, "pid", None),
              "detail": "Orca started for this session"}
    if autostart:
        path = autostart_path(config_home)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "[Desktop Entry]\nType=Application\n"
            "Name=Orca Screen Reader (Dayo autostart)\n"
            "Exec=orca\n"
            "Comment=Started by Dayo Accessibility Center "
            "preference\n"
            "X-GNOME-AutoStart-enabled=true\n")
        result["autostart"] = str(path)
        result["detail"] += ("; login autostart entry "
                             "written")
    return result


def disable(config_home=None, pkill_runner=None):
    """Stop Orca processes and remove Dayo's autostart
    entry. Only Orca processes are targeted."""
    stopped = False
    detail_bits = []
    if pkill_runner is not None:
        rc, _o, _e = pkill_runner(["pkill", "-x", "orca"])
        stopped = rc == 0
    elif _which("pkill"):
        try:
            proc = subprocess.run(
                ["pkill", "-x", "orca"], capture_output=True,
                timeout=10)
            stopped = proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            stopped = False
    else:
        detail_bits.append("pkill unavailable")
    path = autostart_path(config_home)
    removed = False
    if path.is_file():
        path.unlink()
        removed = True
    audit.record("screenreader.disabled", "",
                 stopped=stopped, autostart_removed=removed)
    return {"disabled": True, "stopped": stopped,
            "autostart_removed": removed,
            "detail": ("Orca stopped" if stopped else
                       "no running Orca process found")
                      + ("; login autostart removed"
                         if removed else "")
                      + ("; " + " ".join(detail_bits)
                         if detail_bits else "")}
