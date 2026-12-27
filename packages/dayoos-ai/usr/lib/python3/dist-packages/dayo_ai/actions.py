"""Allowlisted Dayo AI actions + audit log (Phase 17).

Dayo AI never executes arbitrary AI-generated commands and never
performs privileged state changes itself. The v1 action set only
*opens* existing Dayo tools / desktop apps (fixed argv, resolved
binaries, no shell) or returns read-only system information via
the existing Phase 9/11/13 engines. State-changing work stays in
the owning Dayo tool, with its own confirmation and polkit.

Every attempted action is written to the audit log
(``~/.local/share/dayoos-ai/audit.log``, mode 0600).
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

from . import config as _cfg


class ActionError(Exception):
    pass


def audit_path():
    return _cfg.data_home() / "audit.log"


def audit_event(kind, detail, confirmed=None):
    """Append one audit line. Details must never contain secrets."""
    try:
        path = audit_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        conf = "" if confirmed is None else (
            " confirmed" if confirmed else " unconfirmed")
        line = f"{stamp} {kind}{conf}: {detail}\n"
        existed = path.exists()
        with path.open("a") as fh:
            fh.write(line)
        if not existed:
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
    except OSError:
        pass  # audit failures must not break the assistant


def read_audit(lines=100):
    path = audit_path()
    if not path.is_file():
        return []
    try:
        rows = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    return rows[-lines:] if lines else rows


def _devices():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_devices import engine as dev  # noqa: PLC0415
    return dev


def _info_storage():
    from .knowledge import _filesystem_rows  # noqa: PLC0415
    return {"storage": _filesystem_rows()}


def _info_network():
    ifaces = _devices().network_interfaces()
    rows = []
    for iface in ifaces:
        rows.append({
            "name": iface.get("name", "?"),
            "state": iface.get("state", ""),
            "type": iface.get("type", ""),
            "ipv4": iface.get("ipv4", ""),
        })
    return {"interfaces": rows}


def _info_applications():
    apps = []
    seen = set()
    for base in (Path("/usr/share/applications"),
                 Path.home() / ".local/share/applications"):
        if not base.is_dir():
            continue
        for desktop in sorted(base.glob("*.desktop")):
            if desktop.name in seen or len(apps) >= 500:
                continue
            seen.add(desktop.name)
            name = ""
            try:
                for line in desktop.read_text(errors="ignore").splitlines():
                    if line.startswith("Name=") and not name:
                        name = line[5:].strip()
                        break
            except OSError:
                pass
            apps.append({"id": desktop.stem, "name": name or desktop.stem})
    apps.sort(key=lambda a: a["name"].lower())
    return {"count": len(apps), "applications": apps}


def _info_diagnostic():
    detail = {}
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_perf import engine as perf  # noqa: PLC0415
        overview = perf.overview()
        detail["performance"] = {
            "cpu_percent": overview.get("cpu_percent"),
            "ram_percent": overview.get("ram_percent"),
            "label": "Dayo Performance Center live measurement",
        }
    except Exception as exc:  # noqa: BLE001
        detail["performance"] = {
            "available": False,
            "detail": f"Performance Center engine unavailable: {exc}"}
    try:
        detail["storage"] = _info_storage()["storage"][:5]
    except Exception as exc:  # noqa: BLE001
        detail["storage"] = [{"error": str(exc)}]
    detail["note"] = ("Read-only diagnostic. Run Dayo Performance "
                      "Center / Security Center for full detail.")
    return detail


# id -> (label, kind, binaries-or-info-fn, description)
ACTIONS = {
    "open_app_center": ("Open App Center", "open", ["dayo-app-center"],
                        "Launch Dayo App Center to browse/install apps"),
    "open_settings": ("Open Settings", "open", ["systemsettings"],
                      "Launch KDE System Settings"),
    "open_files": ("Open File Manager", "open", ["dolphin"],
                   "Launch the Dolphin file manager"),
    "open_terminal": ("Open Terminal", "open",
                      ["konsole", "x-terminal-emulator", "gnome-terminal"],
                      "Launch a terminal emulator"),
    "open_system_monitor": ("Open System Monitor", "open",
                            ["plasma-systemmonitor", "ksysguard"],
                            "Launch the KDE system monitor"),
    "open_backup": ("Open Backup & Recovery", "open",
                    ["dayo-backup-manager"],
                    "Launch Dayo Backup (Phase 6)"),
    "open_security_center": ("Open Security Center", "open",
                             ["dayo-security-center"],
                             "Launch Dayo Security Center (Phase 14)"),
    "open_update_center": ("Open Update Center", "open",
                           ["dayo-update-center"],
                           "Launch Dayo Update Center (Phase 11)"),
    "open_devices": ("Open Device Manager", "open",
                     ["dayo-device-manager"],
                     "Launch Dayo Device Manager (Phase 9)"),
    "open_performance": ("Open Performance Center", "open",
                         ["dayo-performance-center"],
                         "Launch Dayo Performance Center (Phase 13)"),
    "check_storage": ("Check storage usage", "info", _info_storage,
                      "Report real disk usage via Device Manager data"),
    "network_status": ("Check network status", "info", _info_network,
                       "Report real network interfaces (Phase 9 data)"),
    "list_applications": ("List installed applications", "info",
                          _info_applications,
                          "List user-visible .desktop applications"),
    "system_diagnostic": ("Run system diagnostic", "info",
                          _info_diagnostic,
                          "Read-only performance/storage snapshot"),
}


def _resolve(binaries):
    for name in binaries:
        found = shutil.which(name)
        if found:
            return found
    return None


def available_actions():
    out = []
    for aid, (label, kind, target, desc) in ACTIONS.items():
        if kind == "open":
            resolved = _resolve(target)
            out.append({"id": aid, "label": label, "kind": kind,
                        "description": desc,
                        "available": resolved is not None,
                        "detail": resolved or (
                            f"none of {', '.join(target)} found")})
        else:
            out.append({"id": aid, "label": label, "kind": kind,
                        "description": desc, "available": True,
                        "detail": "read-only information"})
    return out


def describe(action_id):
    if action_id not in ACTIONS:
        raise ActionError(f"unknown action: {action_id!r}")
    label, kind, target, desc = ACTIONS[action_id]
    return {"id": action_id, "label": label, "kind": kind,
            "description": desc}


def perform(action_id, *, confirmed=False, launcher=None, runner=None):
    """Execute an allowlisted action.

    Open-actions require confirmed=True (the GUI asks first, the
    CLI requires --yes); without it, returns a needs_confirmation
    result describing exactly what would happen — nothing runs.
    Info-actions are read-only and run immediately.
    """
    if action_id not in ACTIONS:
        audit_event("action", f"unknown action {action_id!r} rejected",
                    confirmed)
        raise ActionError(f"unknown action: {action_id!r}")
    label, kind, target, desc = ACTIONS[action_id]
    if kind == "open":
        binary = _resolve(target)
        if binary is None:
            audit_event("action", f"{action_id} unavailable", confirmed)
            raise ActionError(
                f"{label}: none of {', '.join(target)} was found on "
                f"this system")
        if not confirmed:
            audit_event("action", f"{action_id} proposed, awaiting "
                                  f"confirmation", False)
            return {"executed": False, "needs_confirmation": True,
                    "action": action_id, "label": label,
                    "command": [binary], "description": desc}
        launch = launcher or (lambda argv: subprocess.Popen(
            argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True))
        launch([binary])
        audit_event("action", f"{action_id} launched {binary}", True)
        return {"executed": True, "action": action_id, "label": label,
                "command": [binary]}
    # info action (read-only)
    try:
        result = target()
    except Exception as exc:  # noqa: BLE001
        audit_event("action", f"{action_id} failed: {exc}", confirmed)
        raise ActionError(f"{label} failed: {exc}") from exc
    audit_event("action", f"{action_id} info collected", confirmed)
    return {"executed": True, "action": action_id, "label": label,
            "result": result}
