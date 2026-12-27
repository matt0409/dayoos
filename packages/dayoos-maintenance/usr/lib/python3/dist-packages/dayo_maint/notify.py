"""Notifications for Dayo maintenance (Phase 19).

Uses the desktop notification system (`notify-send` when
present; KDE/Plasma displays these natively). Deduplication
+ throttling come from config: each notification key fires
at most once per `throttle_minutes` window unless forced.
Categories are independently configurable; nothing is sent
when its category is off.
"""

import json
import shutil
import subprocess
import time
from pathlib import Path

from . import config as _cfg

CATEGORIES = (
    "low_storage", "backup_failed", "update_failed",
    "critical_services", "repeated_crashes",
    "hardware_warnings", "pending_recovery",
    "end_of_support",
)

# Category -> config["notifications"] key (flat shape).
_CATEGORY_KEYS = {
    "low_storage": "low_disk",
    "backup_failed": "failed_backup",
    "update_failed": "failed_update",
    "critical_services": "critical",
    "repeated_crashes": "crash_loop",
    "hardware_warnings": "critical",
    "pending_recovery": "pending_recovery",
    "end_of_support": "end_of_support",
}

_STATE_FILE = "notify-state.json"


def _state_path():
    return _cfg.data_home() / _STATE_FILE


def _load_state():
    path = _state_path()
    if path.is_file():
        try:
            return json.loads(path.read_text())
        except Exception:  # noqa: BLE001
            return {}
    return {}


def _save_state(state):
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(path)


def category_enabled(category, config=None):
    cfg = config or _cfg.load_config()
    settings = cfg.get("notifications", {}) or {}
    if category not in CATEGORIES:
        return False
    if not settings.get("enabled", True):
        return False
    key = _CATEGORY_KEYS.get(category, category)
    return bool(settings.get(key, False))


def should_send(key, category, config=None, now=None,
                force=False):
    cfg = config or _cfg.load_config()
    if not category_enabled(category, cfg):
        return False
    if force:
        return True
    throttle = int((cfg.get("notifications", {}) or {})
                   .get("throttle_minutes", 720)) * 60
    state = _load_state()
    last = state.get(key)
    current = time.time() if now is None else now
    if last is not None and current - float(last) < throttle:
        return False
    return True


def notify(key, category, title, body, *, urgency="normal",
           config=None, force=False, runner=None):
    """Send one notification (deduped/throttled).

    Returns a dict describing what happened — `sent` is
    False with a reason when throttled, disabled, or the
    notification tool is absent.
    """
    cfg = config or _cfg.load_config()
    if not category_enabled(category, cfg):
        return {"sent": False, "reason": "category disabled",
                "category": category}
    if not should_send(key, category, cfg, force=force):
        return {"sent": False, "reason": "throttled",
                "category": category}
    if not shutil.which("notify-send"):
        return {"sent": False,
                "reason": "notify-send not available",
                "category": category}
    argv = ["notify-send", "--app-name=Dayo Maintenance",
            f"--urgency={urgency}", title, body]
    if runner is not None:
        rc, out, err = runner(argv)
    else:
        try:
            proc = subprocess.run(
                argv, capture_output=True, text=True,
                timeout=15)
            rc, out, err = proc.returncode, proc.stdout, \
                proc.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            rc, out, err = 1, "", str(exc)
    if rc == 0:
        state = _load_state()
        state[key] = time.time()
        _save_state(state)
    return {"sent": rc == 0, "returncode": rc,
            "category": category, "key": key,
            "output": (out + err)[:200]}


def notify_from_health(checks, issues=None, config=None,
                       runner=None):
    """Map health/recovery findings to notifications."""
    sent = []
    by_id = {c["id"]: c for c in checks or []}
    storage = by_id.get("storage")
    if storage and storage["status"] == "critical":
        sent.append(notify(
            "low-storage", "low_storage",
            "Low disk space",
            storage["detail"], urgency="critical",
            config=config, runner=runner))
    disks = by_id.get("disks")
    if disks and disks["status"] == "critical":
        sent.append(notify(
            "disk-failing", "hardware_warnings",
            "Drive failing (SMART)",
            disks["detail"], urgency="critical",
            config=config, runner=runner))
    services = by_id.get("services")
    if services and services["status"] == "critical":
        sent.append(notify(
            "critical-services", "critical_services",
            "Critical service failures",
            services["detail"], urgency="critical",
            config=config, runner=runner))
    backup = by_id.get("backup")
    if backup and backup["status"] in ("warning", "critical"):
        sent.append(notify(
            "backup-overdue", "backup_failed",
            "Backup needs attention",
            backup["detail"], urgency="normal",
            config=config, runner=runner))
    for issue in issues or []:
        if issue.get("severity") == "critical":
            sent.append(notify(
                f"recovery-{issue['id']}",
                "pending_recovery",
                f"Recovery needed: {issue['title']}",
                issue.get("evidence", "")[:200],
                urgency="critical", config=config,
                runner=runner))
    return sent


def reset_state():
    path = _state_path()
    if path.exists():
        path.unlink()
    return {"reset": True}
