"""System service manager over systemd (Phase 27 §5).

Structured `systemctl` argv only (no shell). Reads:
list-units (json), show (properties), status text.
Actions (start/stop/restart/enable/disable/mask) are
confirmation-gated argv builders executed through the
system bus by systemctl itself (polkit mediates
privileges — Dayo never elevates silently). Critical
units carry warnings. When no bus is reachable (this
sandbox), reads report unknown with the reason and
builders still produce exact argv for fake-runner tests.
"""

import json
import re

from . import audit, proc as _proc

UNIT_RE = re.compile(
    r"^[A-Za-z0-9_.:@\-]+(\.(service|socket|timer|"
    r"target|mount|device|path|slice|scope))?$")

CRITICAL_UNITS = frozenset({
    "systemd-journald.service",
    "systemd-logind.service", "systemd-udevd.service",
    "dbus.service", "dbus-broker.service",
    "NetworkManager.service", "sddm.service",
    "polkit.service", "systemd-networkd.service",
    "ssh.service", "sshd.service", "cron.service",
    "cronie.service", "rsyslog.service",
    "systemd-timesyncd.service", "upower.service",
    "udisks2.service", "bluetooth.service",
    "systemd-resolved.service",
})

ACTIONS = ("start", "stop", "restart", "reload",
           "enable", "disable", "mask", "unmask")


class ServiceError(Exception):
    pass


def _validate_unit(unit):
    name = str(unit or "").strip()
    if not UNIT_RE.match(name):
        raise ServiceError(f"invalid unit name {unit!r}")
    return name


def is_critical(unit):
    name = _validate_unit(unit)
    if not name.endswith((".service", ".socket",
                          ".target")) and "." not in name:
        name += ".service"
    return name in CRITICAL_UNITS \
        or name.startswith("systemd-")


def list_units(runner=None, states=("active", "failed",
                                    "inactive")):
    tool = _proc.which("systemctl")
    if not tool and runner is None:
        return {"available": False, "units": [],
                "detail": "systemctl (systemd) not "
                          "present"}
    try:
        rc, out, err = _proc.run(
            [tool or "systemctl", "list-units",
             "--type=service", "--all", "--no-pager",
             "--output=json"], timeout=60,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "units": [],
                "detail": str(exc)}
    if rc != 0:
        return {"available": False, "units": [],
                "detail": (err or out).strip()[:300]
                or "systemctl failed (no bus?)"}
    try:
        rows = json.loads(out)
    except ValueError:
        rows = []
    units = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        units.append({
            "name": row.get("unit") or row.get("name"),
            "load": row.get("load"),
            "active": row.get("active"),
            "sub": row.get("sub"),
            "description": row.get("description"),
            "critical": False,
        })
    for unit in units:
        try:
            unit["critical"] = is_critical(unit["name"])
        except ServiceError:
            pass
    failed = [u for u in units if u["active"] == "failed"]
    return {"available": True, "units": units,
            "failed": failed,
            "failed_count": len(failed),
            "detail": None}


def failed_units(runner=None):
    listing = list_units(runner=runner)
    listing["units"] = listing.get("failed", [])
    listing["failed_count"] = len(listing["units"])
    return listing


def unit_status(unit, runner=None):
    name = _validate_unit(unit)
    tool = _proc.which("systemctl")
    if not tool and runner is None:
        return {"available": False, "unit": name,
                "detail": "systemctl not present"}
    try:
        rc, out, err = _proc.run(
            [tool or "systemctl", "show", name,
             "--no-pager",
             "--property=Id,Description,LoadState,"
             "ActiveState,SubState,UnitFileState,"
             "FragmentPath,MemoryCurrent,CPUUsageNSec,"
             "ActiveEnterTimestamp,InactiveEnterTimestamp,"
             "MainPID,NDTransfers", "--value"],
            timeout=30, runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "unit": name,
                "detail": str(exc)}
    if rc != 0:
        return {"available": False, "unit": name,
                "detail": (err or out).strip()[:300]}
    keys = ("Id", "Description", "LoadState",
            "ActiveState", "SubState", "UnitFileState",
            "FragmentPath", "MemoryCurrent",
            "CPUUsageNSec", "ActiveEnterTimestamp",
            "InactiveEnterTimestamp", "MainPID",
            "NRestarts")
    values = out.splitlines()
    props = {}
    for idx, key in enumerate(keys):
        props[key] = values[idx] if idx < len(values) \
            else None
    return {"available": True, "unit": name,
            "properties": props,
            "critical": is_critical(name),
            "detail": None}


def action_argv(action, unit, runner=None):
    verb = str(action or "").lower()
    if verb not in ACTIONS:
        raise ServiceError(
            f"unsupported action {action!r} (choose: "
            f"{', '.join(ACTIONS)})")
    name = _validate_unit(unit)
    tool = _proc.which("systemctl") or "systemctl"
    extra = []
    if verb in ("enable", "disable"):
        extra = ["--no-pager"]
    return [tool, verb, *extra, name]


def perform_action(action, unit, confirm=False,
                   runner=None):
    """Execute via systemctl (bus + polkit mediate).
    Confirmation mandatory; critical units warned."""
    name = _validate_unit(unit)
    verb = str(action or "").lower()
    if verb not in ACTIONS:
        raise ServiceError(
            f"unsupported action {action!r}")
    if not confirm:
        raise ServiceError(
            f"{verb} on {name} requires explicit "
            f"confirmation")
    critical = is_critical(name)
    argv = action_argv(verb, name, runner=runner)
    try:
        rc, out, err = _proc.run(argv, timeout=120,
                                 runner=runner)
    except _proc.ProcError as exc:
        raise ServiceError(str(exc)) from exc
    audit.record("service.action", f"{verb} {name}",
                 critical=critical, rc=rc)
    return {"performed": rc == 0, "action": verb,
            "unit": name, "rc": rc,
            "critical": critical,
            "warning": "critical system service — "
                       "verify the desktop/network "
                       "still work" if critical
            else None,
            "detail": (out or err).strip()[:300],
            "argv_note": "executed through systemctl; "
                         "polkit may prompt separately"}


def dependencies(unit, runner=None, direction="requires"):
    """Wants=/Requires= style deps via `systemctl show
    -p Wants,Requires,After,Before`."""
    name = _validate_unit(unit)
    tool = _proc.which("systemctl")
    if not tool and runner is None:
        return {"available": False, "unit": name,
                "detail": "systemctl not present"}
    try:
        rc, out, err = _proc.run(
            [tool or "systemctl", "show", name,
             "--no-pager",
             "--property=Wants,Requires,After,Before,"
             "Conflicts,BindsTo,PartOf"], timeout=30,
            runner=runner)
    except _proc.ProcError as exc:
        return {"available": False, "unit": name,
                "detail": str(exc)}
    if rc != 0:
        return {"available": False, "unit": name,
                "detail": (err or out).strip()[:300]}
    deps = {}
    for line in out.splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            deps[key.strip()] = value.split()
    return {"available": True, "unit": name,
            "dependencies": deps,
            "note": "dependency graph from unit "
                    "properties; reverse deps via "
                    "`systemctl list-dependencies "
                    "--reverse` in a terminal"}
