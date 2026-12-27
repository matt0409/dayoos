"""Dayo Update Center engine (Phase 11).

Layered on the real infrastructure of previous phases — nothing here
reimplements apt:

* update listing/transactions/history: dayo_appcenter (Phase 8)
  — confirm + admin + one-at-a-time lock + structured argv enforced
  there, and again (confirm-before-admin ordering) here;
* runtime versions/updates: dayo_compat (Phase 7);
* pre-update backups/snapshots: dayo_backup (Phase 6), including its
  honest Btrfs-capability refusal;
* security classification: `apt-cache policy` origin archives — a
  package is a *security* update only when the candidate version
  comes from a `*-security` archive (suite name is the fast path,
  policy is the authority). The source archive is always shown.

This module never runs the GUI as root, never disables signature
verification, never adds repositories automatically, and never
restarts the machine. Automatic *installs* only happen through the
admin-enabled system service (marker file + root), or an explicit
confirmed action.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import time
from pathlib import Path


class UpdateError(Exception):
    """Refusal or precondition failure with a user-actionable message."""


class ConfirmationRequired(UpdateError):
    pass


# --------------------------------------------------------------------------- #
# Paths / settings / state
# --------------------------------------------------------------------------- #
def config_home():
    return Path(os.environ.get("XDG_CONFIG_HOME")
                or Path.home() / ".config")


def state_home():
    return Path(os.environ.get("XDG_STATE_HOME")
                or Path.home() / ".local" / "state")


def settings_path():
    return config_home() / "dayoos" / "update-center" / "settings.json"


def state_dir():
    return state_home() / "dayoos" / "update-center"


def last_check_path():
    return state_dir() / "last-check.json"


def notifications_path():
    return state_dir() / "notifications.json"


DEFAULT_SETTINGS = {
    "auto_check": False,
    "interval_hours": 24,
    "auto_install_security": False,
    "notify_available": True,
    "notify_security": True,
    "notify_completed": True,
    "preupdate_backup": True,
}


def load_settings():
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
        merged = dict(DEFAULT_SETTINGS)
        merged.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
        return merged
    except (OSError, ValueError):
        return dict(DEFAULT_SETTINGS)


def save_settings(settings):
    path = settings_path()
    unknown = set(settings) - set(DEFAULT_SETTINGS)
    if unknown:
        raise UpdateError(f"Unknown settings keys: {sorted(unknown)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = dict(DEFAULT_SETTINGS)
    merged.update(settings)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(merged, indent=2))
    tmp.replace(path)
    return merged


# --------------------------------------------------------------------------- #
# Helpers / lazy cross-phase imports
# --------------------------------------------------------------------------- #
def _run(args, timeout=180):
    proc = subprocess.run([str(a) for a in args], capture_output=True,
                          text=True, timeout=timeout)
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def _require_admin(what):
    if not _is_root():
        raise UpdateError(
            f"{what} needs administrator privileges. Re-run via pkexec, "
            f"e.g. pkexec dayo-updates {what.split()[0]} ...")


def _require_confirm(confirm, what):
    if not confirm:
        raise ConfirmationRequired(
            f"Confirmation required for: {what}. Nothing was changed.")


def _appcenter():
    try:
        from dayo_appcenter import engine as ac
        return ac
    except ImportError as exc:
        raise UpdateError(
            "The Dayo App Center engine (dayoos-appcenter) is required "
            "for package operations and is not available.") from exc


def _compat():
    try:
        from dayo_compat import engine as compat
        return compat
    except ImportError as exc:
        raise UpdateError(
            "The Dayo compatibility engine (dayoos-compat) is required "
            "and is not available.") from exc


def _backup():
    try:
        from dayo_backup import engine as backup
        return backup
    except ImportError as exc:
        raise UpdateError(
            "The Dayo Backup engine (dayoos-backup) is required for "
            "pre-update backups and is not available.") from exc


def _record_history(entry):
    try:
        _appcenter().record_history(entry)
    except UpdateError:
        pass  # history is best-effort when appcenter is absent


def proc_root():
    return Path(os.environ.get("DAYO_PROC", "/proc"))


def kernel_release():
    try:
        return (proc_root() / "sys/kernel/osrelease").read_text().strip()
    except OSError:
        return platform.release()


# --------------------------------------------------------------------------- #
# Security classification (apt-cache policy is the authority)
# --------------------------------------------------------------------------- #
def security_source(package, candidate=None, suite=None):
    """Return the security archive URI serving the candidate version,
    or None. Fast path: suite contains 'security'. Authority:
    apt-cache policy version table for the candidate stanza."""
    if suite and "security" in suite:
        # Still confirm via policy when available; fall back to suite.
        uri = _policy_security_uri(package, candidate)
        return uri or f"suite:{suite}"
    return _policy_security_uri(package, candidate)


def _policy_security_uri(package, candidate):
    if not shutil.which("apt-cache"):
        return None
    try:
        rc, out, _ = _run(["apt-cache", "policy", package], timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if rc != 0:
        return None
    in_candidate = False
    for line in out.splitlines():
        stripped = line.strip()
        # Version stanza headers look like: "*** 1.2.3 500" or "1.2.3 500"
        m = re.match(r"^(?:\*\*\*\s+)?(\S+)\s+\d+\s*$", stripped)
        if m:
            in_candidate = candidate is None or m.group(1) == candidate
            if candidate is None:
                return None  # without a candidate we cannot attribute
            continue
        if in_candidate:
            m2 = re.match(r"^\d+\s+(\S+)\s+(\S+)\s+", stripped)
            if m2 and "security" in (m2.group(1) + " " + m2.group(2)):
                return f"{m2.group(1)} {m2.group(2)}"
    return None


def classify_updates(apt_updates):
    """Enrich appcenter apt_updates() rows with security flags+sources."""
    enriched = []
    for upd in apt_updates:
        source = security_source(upd.get("name"), upd.get("version"),
                                 upd.get("suite"))
        enriched.append({**upd, "security": bool(source),
                         "security_source": source})
    return enriched


# --------------------------------------------------------------------------- #
# Checking / refreshing / installing
# --------------------------------------------------------------------------- #
def check_updates():
    ac = _appcenter()
    result = ac.all_updates()
    apt_list = classify_updates(result.get("apt") or [])
    summary = {
        "apt": apt_list,
        "flatpak": result.get("flatpak") or [],
        "apt_error": result.get("apt_error"),
        "security_count": sum(1 for u in apt_list if u["security"]),
        "apt_count": len(apt_list),
        "flatpak_count": len(result.get("flatpak") or []),
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    state_dir().mkdir(parents=True, exist_ok=True)
    try:
        last_check_path().write_text(json.dumps(summary, indent=2))
    except OSError:
        pass
    return summary


def refresh_metadata(confirm=False, progress=None, cancel_event=None):
    """apt-get update: the only way lists get honest. Root + confirmed."""
    _require_confirm(confirm, "refreshing package metadata (apt-get update)")
    _require_admin("refresh package metadata")
    ac = _appcenter()
    try:
        rc, tail = ac._run_stream(["apt-get", "update"], progress,
                                  cancel_event)
    except BaseException as exc:  # noqa: BLE001 - recorded then re-raised
        _record_history({"action": "refresh", "format": "apt", "id": "apt",
                         "result": "failed", "detail": str(exc)[:300]})
        raise
    _record_history({"action": "refresh", "format": "apt", "id": "apt",
                     "result": "success" if rc == 0 else "failed",
                     "detail": tail[-300:]})
    if rc != 0:
        raise UpdateError(f"apt-get update failed:\n{tail[-1200:]}")
    return {"refreshed": True, "output_tail": tail[-400:]}


def _validated_names(names):
    ac = _appcenter()
    for name in names:
        ac.validate_package_name(name)
    return list(names)


def install_updates(names=None, security_only=False, include_flatpak=False,
                    confirm=False, progress=None, cancel_event=None):
    """Install APT updates (all, named, or security-only) and optionally
    Flatpak updates, one confirmed transaction at a time via the App
    Center engine. Success is only reported per-package after apt
    confirms — the engine returns exactly what apt returned."""
    _require_confirm(confirm, "installing updates")
    _require_admin("install updates")
    ac = _appcenter()
    if names is None:
        current = check_updates()
        if security_only:
            names = [u["name"] for u in current["apt"] if u["security"]]
        else:
            names = [u["name"] for u in current["apt"]]
    names = _validated_names(names)
    results = []
    for name in names:
        # appcenter.apt_upgrade enforces confirm+admin again per pkg.
        results.append({"name": name,
                        "result": ac.apt_upgrade(name, confirm=True,
                                                 progress=progress,
                                                 cancel_event=cancel_event)})
    flatpak_result = None
    if include_flatpak:
        flatpak_result = ac.flatpak_update(confirm=True)
    return {"apt": results, "flatpak": flatpak_result,
            "security_only": bool(security_only)}


def reboot_required():
    path = Path(os.environ.get(
        "DAYO_REBOOT_REQUIRED", "/var/run/reboot-required"))
    if not path.exists():
        return {"required": False, "packages": [], "file": str(path)}
    pkgs = []
    pkgs_file = path.with_name(path.name + ".pkgs")
    if pkgs_file.exists():
        try:
            pkgs = [l.strip() for l in pkgs_file.read_text().splitlines()
                    if l.strip()]
        except OSError:
            pkgs = []
    return {"required": True, "packages": pkgs, "file": str(path)}


def last_successful_update():
    try:
        history = _appcenter().read_history(limit=500)
    except UpdateError:
        return None
    for entry in reversed(history):
        if entry.get("result") == "success" and entry.get("action") \
                in ("update", "install", "refresh"):
            return entry
    return None


# --------------------------------------------------------------------------- #
# Package Management Center (dpkg facts + appcenter transactions)
# --------------------------------------------------------------------------- #
def installed_packages():
    """dpkg-query fact table: name, version, arch, installed size (KiB),
    Essential flag, Priority. Empty when dpkg-query is unavailable."""
    if not shutil.which("dpkg-query"):
        return []
    fmt = "${Status}\\t${Package}\\t${Version}\\t${Architecture}\\t" \
          "${Installed-Size}\\t${Essential}\\t${Priority}\\n"
    try:
        rc, out, _ = _run(["dpkg-query", "-W", f"-f={fmt}"], timeout=120)
    except (OSError, subprocess.SubprocessError):
        return []
    if rc != 0:
        return []
    packages = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 7 or "install ok installed" not in parts[0]:
            continue
        try:
            size_kb = int(parts[4]) if parts[4] else None
        except ValueError:
            size_kb = None
        packages.append({
            "name": parts[1], "version": parts[2], "arch": parts[3],
            "installed_size_kb": size_kb,
            "essential": parts[5].strip() == "yes",
            "priority": parts[6].strip() or None,
        })
    return packages


def _running_kernel_package():
    return f"linux-image-{kernel_release()}"


def protection_reason(name, packages=None):
    """Why a package must not be removed from here, or None.

    Rule-based (dpkg metadata), not a hardcoded guess-list: Essential
    packages, Priority: required, Dayo meta-packages, and the running
    kernel image are protected. apt itself remains the final guard."""
    if name.startswith("dayoos-"):
        return (f"{name} is a Dayo OS meta-package; removing it from the "
                "Package Center is refused. Use the App Center / apt "
                "explicitly if you really intend this.")
    if name == _running_kernel_package():
        return (f"{name} is the running kernel; removing it would leave "
                "the system unbootable.")
    if packages is None:
        packages = installed_packages()
    for pkg in packages:
        if pkg["name"] == name:
            if pkg["essential"]:
                return f"{name} is marked Essential in dpkg metadata; removal refused."
            if pkg["priority"] == "required":
                return f"{name} has Priority: required; removal refused here."
            return None
    return None


def remove_package(name, confirm=False, progress=None, cancel_event=None):
    _require_confirm(confirm, f"removing package {name}")
    ac = _appcenter()
    ac.validate_package_name(name)
    reason = protection_reason(name)
    if reason:
        raise UpdateError(reason)
    return ac.apt_remove(name, confirm=True, progress=progress,
                         cancel_event=cancel_event)


def orphan_packages():
    """apt-get -s autoremove simulation: read-only listing of packages
    apt considers no longer needed. Nothing is removed by listing."""
    if not shutil.which("apt-get"):
        return {"available": False, "orphans": [],
                "reason": "apt-get not found."}
    try:
        rc, out, err = _run(["apt-get", "-s", "autoremove"], timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "orphans": [], "reason": str(exc)}
    if rc != 0:
        return {"available": False, "orphans": [],
                "reason": (err or out)[-300:]}
    orphans = []
    for line in out.splitlines():
        m = re.match(r"Remv\s+(\S+)\s+\[([^\]]+)\]", line)
        if m:
            orphans.append({"name": m.group(1), "version": m.group(2)})
    return {"available": True, "orphans": orphans}


def clean_orphans(confirm=False, progress=None, cancel_event=None):
    _require_confirm(confirm, "removing orphaned packages (apt-get autoremove)")
    _require_admin("remove orphaned packages")
    ac = _appcenter()
    try:
        rc, tail = ac._run_stream(["apt-get", "autoremove", "-y"], progress,
                                  cancel_event)
    except BaseException as exc:  # noqa: BLE001
        _record_history({"action": "autoremove", "format": "apt",
                         "id": "autoremove", "result": "failed",
                         "detail": str(exc)[:300]})
        raise
    _record_history({"action": "autoremove", "format": "apt",
                     "id": "autoremove",
                     "result": "success" if rc == 0 else "failed",
                     "detail": tail[-300:]})
    if rc != 0:
        raise UpdateError(f"apt-get autoremove failed:\n{tail[-1200:]}")
    return {"cleaned": True, "output_tail": tail[-400:]}


# --------------------------------------------------------------------------- #
# Maintenance: cache, database health, repair
# --------------------------------------------------------------------------- #
def apt_archives_dir():
    return Path(os.environ.get("DAYO_APT_ARCHIVES",
                               "/var/cache/apt/archives"))


def cache_info():
    directory = apt_archives_dir()
    total = 0
    count = 0
    if directory.is_dir():
        for deb in directory.glob("*.deb"):
            try:
                total += deb.stat().st_size
                count += 1
            except OSError:
                continue
    return {"path": str(directory), "deb_count": count, "bytes": total}


def clean_cache(confirm=False, progress=None, cancel_event=None):
    _require_confirm(confirm, "cleaning the apt package cache (apt-get clean)")
    _require_admin("clean the package cache")
    ac = _appcenter()
    rc, tail = ac._run_stream(["apt-get", "clean"], progress, cancel_event)
    _record_history({"action": "cache-clean", "format": "apt",
                     "id": "cache", "result": "success" if rc == 0 else "failed",
                     "detail": tail[-300:]})
    if rc != 0:
        raise UpdateError(f"apt-get clean failed:\n{tail[-800:]}")
    return {"cleaned": True}


def db_health():
    """dpkg --audit + lock holders. Detection only."""
    result = {"audit": None, "lock": None}
    if shutil.which("dpkg"):
        try:
            rc, out, err = _run(["dpkg", "--audit"], timeout=60)
            result["audit"] = {
                "returncode": rc,
                "problems": [l for l in out.splitlines() if l.strip()],
                "healthy": rc == 0 and not out.strip(),
            }
        except (OSError, subprocess.SubprocessError) as exc:
            result["audit"] = {"healthy": False, "error": str(exc)}
    lock_path = Path(os.environ.get("DAYO_DPKG_LOCK",
                                    "/var/lib/dpkg/lock-frontend"))
    result["lock"] = {"path": str(lock_path), "exists": lock_path.exists(),
                      "note": ("lock file present (normal while apt/dpkg "
                               "runs; a stale lock after a crash is "
                               "handled by apt itself)" if lock_path.exists()
                               else "no dpkg lock present")}
    return result


def repair_packages(confirm=False, progress=None, cancel_event=None):
    """dpkg --configure -a then apt-get -f install. The documented
    recovery path after an interrupted transaction; root+confirmed."""
    _require_confirm(confirm, "repairing the package database "
                              "(dpkg --configure -a; apt-get -f install)")
    _require_admin("repair the package database")
    ac = _appcenter()
    steps = []
    for argv, label in ((["dpkg", "--configure", "-a"], "dpkg --configure -a"),
                        (["apt-get", "-f", "install", "-y"],
                         "apt-get -f install -y")):
        rc, tail = ac._run_stream(argv, progress, cancel_event)
        steps.append({"step": label, "returncode": rc,
                      "output_tail": tail[-400:]})
        if rc != 0:
            _record_history({"action": "repair", "format": "apt",
                             "id": "dpkg", "result": "failed",
                             "detail": label})
            raise UpdateError(f"Repair step failed: {label}\n{tail[-1000:]}")
    _record_history({"action": "repair", "format": "apt", "id": "dpkg",
                     "result": "success", "detail": "dpkg configure + apt -f install"})
    return {"repaired": True, "steps": steps}


# --------------------------------------------------------------------------- #
# Transactions / queue (App Center history is the single source)
# --------------------------------------------------------------------------- #
def _lock_state():
    try:
        lock = _appcenter().lock_path()
        if not lock.exists():
            return {"held": False}
        try:
            pid = int(lock.read_text().strip() or "0")
        except (OSError, ValueError):
            pid = None
        alive = False
        if pid:
            try:
                os.kill(pid, 0)
                alive = True
            except OSError:
                alive = False
        return {"held": alive, "pid": pid,
                "note": ("transaction in progress" if alive else
                         "stale lock (owner gone); next transaction "
                         "will reclaim it")}
    except UpdateError:
        return {"held": False, "note": "appcenter unavailable"}


def transactions(limit=100):
    try:
        history = _appcenter().read_history(limit=limit)
    except UpdateError:
        history = []
    return {
        "lock": _lock_state(),
        "entries": list(reversed(history)),
        "counts": {
            "success": sum(1 for e in history if e.get("result") == "success"),
            "failed": sum(1 for e in history if e.get("result") == "failed"),
            "cancelled": sum(1 for e in history if e.get("result") == "cancelled"),
        },
    }


def retry_transaction(index, confirm=False, progress=None, cancel_event=None):
    """Re-run a recorded install/remove/update/repair by history index
    (0 = most recent). Confirmation + admin enforced by appcenter."""
    _require_confirm(confirm, f"retrying transaction #{index}")
    history = transactions()["entries"]
    if not (0 <= index < len(history)):
        raise UpdateError(f"No transaction at index {index}.")
    entry = history[index]
    ac = _appcenter()
    action, fmt, ident = entry.get("action"), entry.get("format"), entry.get("id")
    if fmt == "apt" and action == "install":
        return ac.apt_install(ident, confirm=True, progress=progress,
                              cancel_event=cancel_event)
    if fmt == "apt" and action == "remove":
        return ac.apt_remove(ident, confirm=True, progress=progress,
                             cancel_event=cancel_event)
    if fmt == "apt" and action == "update":
        return ac.apt_upgrade(ident if ident != "all" else None,
                              confirm=True, progress=progress,
                              cancel_event=cancel_event)
    if fmt == "flatpak" and action == "update":
        return ac.flatpak_update(confirm=True)
    if fmt == "flatpak" and action == "repair":
        return ac.flatpak_repair(confirm=True)
    raise UpdateError(
        f"Transaction #{index} ({action}/{fmt}/{ident}) cannot be "
        "retried automatically; run it manually from the App Center.")


# --------------------------------------------------------------------------- #
# Notifications (notify-send; deduplicated; settings-gated)
# --------------------------------------------------------------------------- #
def _notify_state():
    try:
        return json.loads(notifications_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _should_notify(key, cooldown_hours=24):
    state = _notify_state()
    last = state.get(key)
    if last is None:
        return True
    try:
        return (time.time() - float(last)) >= cooldown_hours * 3600
    except (TypeError, ValueError):
        return True


def _mark_notified(key):
    state = _notify_state()
    state[key] = time.time()
    try:
        notifications_path().parent.mkdir(parents=True, exist_ok=True)
        notifications_path().write_text(json.dumps(state, indent=2))
    except OSError:
        pass


def notify(title, body, urgency="normal", key=None, cooldown_hours=24):
    """Desktop notification via libnotify. Returns what happened;
    deduplicates by `key` within the cooldown and honours the
    notify_available setting for update alerts (key='updates')."""
    if key == "updates" and not load_settings().get("notify_available", True):
        return {"sent": False, "reason": "notifications disabled in settings"}
    if key and not _should_notify(key, cooldown_hours):
        return {"sent": False, "reason": "duplicate suppressed (cooldown)"}
    if not shutil.which("notify-send"):
        return {"sent": False, "reason": "notify-send not installed "
                "(package: libnotify-bin)"}
    rc, out, err = _run(["notify-send", "-a", "Dayo Update Center",
                         "-u", urgency, title, body], timeout=30)
    if rc != 0:
        return {"sent": False, "reason": (err or out)[-300:]}
    if key:
        _mark_notified(key)
    return {"sent": True}


def check_and_notify():
    """Timer entry point: check, persist, notify per settings."""
    summary = check_updates()
    notes = []
    settings = load_settings()
    if summary["security_count"] and settings.get("notify_security", True):
        notes.append(notify(
            "Dayo security updates available",
            f"{summary['security_count']} security update(s) are waiting "
            "in the Update Center.",
            urgency="critical", key="security"))
    elif summary["apt_count"] or summary["flatpak_count"]:
        if settings.get("notify_available", True):
            notes.append(notify(
                "Dayo updates available",
                f"{summary['apt_count']} package update(s) and "
                f"{summary['flatpak_count']} Flatpak update(s) available.",
                key="updates"))
    reboot = reboot_required()
    if reboot["required"]:
        notes.append(notify(
            "Restart required",
            "A package update marked the system as requiring a restart "
            f"({', '.join(reboot['packages'][:3])}). Restart when ready — "
            "Dayo will never restart for you.",
            urgency="critical", key="reboot"))
    if summary.get("apt_error"):
        notes.append(notify(
            "Update check problem",
            f"The package manager reported: {summary['apt_error'][:200]}",
            urgency="critical", key="check-error", cooldown_hours=6))
    return {"summary": summary, "notifications": notes}


# --------------------------------------------------------------------------- #
# Scheduler toggles (systemd user timer / admin-gated system service)
# --------------------------------------------------------------------------- #
def auto_security_marker():
    return Path(os.environ.get("DAYO_AUTO_SECURITY_MARKER",
                               "/etc/dayoos/auto-security.enabled"))


def enable_auto_check(confirm=False):
    _require_confirm(confirm, "enabling the daily update check timer")
    if not shutil.which("systemctl"):
        raise UpdateError("systemctl not found (systemd required).")
    rc, out, err = _run(["systemctl", "--user", "enable", "--now",
                         "dayoos-update-check.timer"], timeout=60)
    if rc != 0:
        raise UpdateError(f"enabling update-check timer failed: "
                          f"{(err or out)[-300:]}")
    settings = load_settings()
    settings["auto_check"] = True
    save_settings(settings)
    return {"enabled": True, "scope": "user timer dayoos-update-check.timer"}


def disable_auto_check(confirm=False):
    _require_confirm(confirm, "disabling the daily update check timer")
    if shutil.which("systemctl"):
        _run(["systemctl", "--user", "disable", "--now",
              "dayoos-update-check.timer"], timeout=60)
    settings = load_settings()
    settings["auto_check"] = False
    save_settings(settings)
    return {"enabled": False}


def set_auto_security(enabled, confirm=False):
    """Admin-gated: creates/removes the marker the system service
    checks, and enables/disables its timer. Run under pkexec."""
    _require_confirm(confirm,
                     ("enabling" if enabled else "disabling")
                     + " automatic security updates")
    _require_admin("change automatic security update setting")
    marker = auto_security_marker()
    if enabled:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(
            "# Dayo OS: automatic security updates enabled by the "
            "administrator via Dayo Update Center.\n")
        if shutil.which("systemctl"):
            rc, out, err = _run(["systemctl", "enable", "--now",
                                 "dayoos-auto-security.timer"], timeout=60)
            if rc != 0:
                raise UpdateError(f"enabling auto-security timer failed: "
                                  f"{(err or out)[-300:]}")
    else:
        if shutil.which("systemctl"):
            _run(["systemctl", "disable", "--now",
                  "dayoos-auto-security.timer"], timeout=60)
        try:
            marker.unlink()
        except OSError:
            pass
    settings = load_settings()
    settings["auto_install_security"] = bool(enabled)
    save_settings(settings)
    return {"auto_install_security": bool(enabled), "marker": str(marker)}


# --------------------------------------------------------------------------- #
# Compatibility runtime versions (Phase 7), update guidance
# --------------------------------------------------------------------------- #
def _status_check_detail(status, check_name):
    for check in status.get("checks", []):
        if check.get("name") == check_name:
            return check.get("detail")
    return None


def compat_runtime_versions():
    compat = _compat()
    runtimes = {}
    try:
        wine = compat.windows_status()
        runtimes["wine"] = {
            "version": _status_check_detail(wine, "wine binary"),
            "prefixes": _status_check_detail(wine, "wine prefixes"),
            "update": compat.runtime_updates(compat.WINDOWS),
        }
    except Exception as exc:  # noqa: BLE001 - honest partial report
        runtimes["wine"] = {"error": str(exc)}
    try:
        android = compat.android_status()
        runtimes["waydroid"] = {
            "version": _status_check_detail(android, "waydroid binary"),
            "update": compat.runtime_updates(compat.ANDROID),
        }
    except Exception as exc:  # noqa: BLE001
        runtimes["waydroid"] = {"error": str(exc)}
    # Proton: user-managed (Steam/umu), detection only — never modified.
    proton_paths = [Path.home() / ".steam", Path.home() / ".local" / "share" / "Steam"]
    umu = shutil.which("umu-run")
    runtimes["proton"] = {
        "steam_detected": any(p.exists() for p in proton_paths),
        "umu_run": umu,
        "note": "Proton is managed by Steam/umu (user-installed); Dayo "
                "detects it and never modifies Proton installs or game prefixes.",
    }
    try:
        mac = compat.macos_status()
        runtimes["darling"] = {"status": mac,
                               "note": "EXPERIMENTAL research route; no "
                                       "automatic updates."}
    except Exception as exc:  # noqa: BLE001
        runtimes["darling"] = {"error": str(exc)}
    return runtimes


def upgrade_wine(confirm=False, progress=None, cancel_event=None):
    """Wine comes from apt on Dayo: upgrade the wine64/wine packages
    through the App Center transaction path. Prefixes untouched."""
    _require_confirm(confirm, "upgrading Wine packages via apt")
    _require_admin("upgrade Wine")
    ac = _appcenter()
    installed = {p["name"] for p in installed_packages()}
    target = "wine64" if "wine64" in installed else \
        "wine" if "wine" in installed else None
    if not target:
        raise UpdateError(
            "Wine is not installed via apt on this system (nothing to "
            "upgrade). Install it from the App Center or Device Manager "
            "Driver Center first.")
    return {target: ac.apt_upgrade(target, confirm=True, progress=progress,
                                   cancel_event=cancel_event)}


# --------------------------------------------------------------------------- #
# Pre-update backup / snapshot (Phase 6), rollback honesty
# --------------------------------------------------------------------------- #
def preupdate_backup(dest=None, confirm=False, progress=None,
                     cancel_event=None):
    """Config backup of /etc via Phase 6 (scope=system needs root and
    refuses honestly otherwise). Callers may run under pkexec."""
    _require_confirm(confirm, "creating a pre-update configuration backup")
    backup = _backup()
    dest = dest or str(Path.home() / "DayoBackups")
    manifest = backup.create_backup(
        ["/etc"], dest, backup_type="config", scope="system",
        label="pre-update", progress=progress,
        cancel_event=cancel_event)
    return {"backup": str(dest), "manifest_id": manifest.get("id")
            if isinstance(manifest, dict) else None,
            "note": "Restore with Dayo Backup Manager before/after "
                    "troubleshooting an update."}


def snapshot_capability():
    try:
        return _backup().btrfs_snapshot_status("/")
    except UpdateError as exc:
        return {"supported": False, "reason": str(exc)}


def rollback_guidance():
    snap = snapshot_capability()
    lines = [
        "Rollback on Dayo OS:",
        "- Preferred: restore the pre-update configuration backup with "
        "the Dayo Backup Manager (Phase 6), then re-run "
        "`dayo-updates repair` if apt/dpkg was left mid-transaction.",
        "- Interrupted transaction: `dayo-updates repair` "
        "(dpkg --configure -a + apt-get -f install, confirmed + admin).",
    ]
    if snap.get("supported"):
        lines.append(
            "- This system's root filesystem is Btrfs and snapshot tools "
            "are present: Phase 6 Btrfs snapshots are available via the "
            "Backup Manager (create/list/delete are implemented there).")
    else:
        lines.append(
            f"- Btrfs snapshots unavailable here: {snap.get('reason')} "
            "Full-system filesystem rollback therefore does not exist "
            "on this install; config backups + reinstall are the "
            "supported paths. Dayo does not promise rollback the "
            "filesystem cannot provide.")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Release information + overview
# --------------------------------------------------------------------------- #
def os_release():
    path = Path(os.environ.get("DAYO_OS_RELEASE", "/etc/os-release"))
    info = {}
    try:
        for line in path.read_text().splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                info[key.strip()] = value.strip().strip('"')
    except OSError:
        pass
    return info


def release_info():
    osr = os_release()
    base_version = None
    for pkg in installed_packages():
        if pkg["name"] == "dayoos-base":
            base_version = pkg["version"]
            break
    de_version = None
    if shutil.which("plasmashell"):
        try:
            rc, out, _ = _run(["plasmashell", "--version"], timeout=30)
            if rc == 0:
                de_version = out.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    notes_path = Path("/usr/share/dayoos/updates/release-notes.md")
    if not notes_path.is_file():
        for parent in Path(__file__).resolve().parents:
            cand = parent / "usr/share/dayoos/updates/release-notes.md"
            if cand.is_file():
                notes_path = cand
                break
    return {
        "name": osr.get("PRETTY_NAME") or osr.get("NAME") or "Dayo OS",
        "version_id": osr.get("VERSION_ID"),
        "build_id": osr.get("BUILD_ID"),
        "dayoos_base_version": base_version,
        "kernel": kernel_release(),
        "desktop": de_version,
        "base_distribution": osr.get("ID"),
        "channel": "stable",
        "channels_note": "Stable (the configured distribution suites) is "
                         "the only channel that exists on this system. "
                         "Testing/Development are not configured and are "
                         "not advertised.",
        "release_notes": str(notes_path),
    }


def overview():
    settings = load_settings()
    last_check = None
    try:
        last_check = json.loads(last_check_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {
        "release": release_info(),
        "settings": settings,
        "reboot_required": reboot_required(),
        "last_check": ({"at": last_check.get("checked_at"),
                        "apt": last_check.get("apt_count"),
                        "security": last_check.get("security_count"),
                        "flatpak": last_check.get("flatpak_count")}
                       if last_check else None),
        "last_successful_update": last_successful_update(),
        "lock": _lock_state(),
        "snapshot_capability": snapshot_capability(),
    }
