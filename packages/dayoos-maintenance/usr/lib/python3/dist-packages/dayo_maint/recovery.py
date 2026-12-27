"""Guided automatic recovery for Dayo OS (Phase 19).

Detection first, mutation last — always in this order:
detect → collect evidence → explain → propose allowlisted
repairs → recovery point (bounded config copies) →
confirmation → execute (pkexec for admin repairs) →
re-detect to verify → recovery log.

Repairs are a closed allowlist mapped to fixed argv; there
is no path from a detector (or an AI suggestion) to arbitrary
commands. Hardware failure is detected and *explained*,
never "repaired" in software.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import config as _cfg
from . import health as _health
from .tasks import _default_runner


class RecoveryError(Exception):
    pass


def _log_path():
    return _cfg.data_home() / "recovery-log.jsonl"


def _record(entry):
    path = _log_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime()), **entry}
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def recovery_log(limit=50):
    path = _log_path()
    if not path.is_file():
        return []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return list(reversed(out))


# ------------------------------------------------------------------ #
# Detectors: each returns issue dicts (never mutates anything).

def detect(config=None, runner=None):
    cfg = config or _cfg.load_config()
    checks = {c["id"]: c for c in _health.run_checks(
        config=cfg, runner=runner)}
    issues = []

    pkg = checks.get("packages")
    if pkg and pkg["status"] == "critical":
        issues.append({
            "id": "broken-packages",
            "title": "Broken package state (dpkg --audit)",
            "severity": "critical",
            "evidence": pkg["evidence"] or pkg["detail"],
            "explanation": "apt/dpkg reports packages half-"
                           "configured or broken dependencies — "
                           "common after an interrupted update.",
            "repairs": ["repair-packages"],
        })

    services = checks.get("services")
    if services and services["status"] == "warning":
        issues.append({
            "id": "failed-services",
            "title": "Failed systemd services",
            "severity": "warning",
            "evidence": services["evidence"] or services["detail"],
            "explanation": "One or more units failed at boot "
                           "or during runtime. Restarting is "
                           "safe for non-critical units; "
                           "critical ones need inspection.",
            "repairs": ["restart-failed-services"],
        })

    storage = checks.get("storage")
    if storage and storage["status"] in ("warning", "critical"):
        issues.append({
            "id": "low-disk",
            "title": "Low disk space",
            "severity": storage["status"],
            "evidence": storage["evidence"],
            "explanation": storage["detail"],
            "repairs": ["reclaim-cache"],
        })

    fs = checks.get("filesystem")
    if fs and fs["status"] == "critical":
        issues.append({
            "id": "root-readonly",
            "title": "Root filesystem read-only",
            "severity": "critical",
            "evidence": fs["evidence"],
            "explanation": "The root filesystem remounted "
                           "read-only — often a filesystem "
                           "error. Software cannot safely "
                           "repair a mounted root; use the "
                           "recovery boot entry to check it.",
            "repairs": [],
            "manual_steps": [
                "Back up important files from the live ISO.",
                "Boot the Dayo recovery entry.",
                "Run a filesystem check on the unmounted "
                "filesystem (e2fsck for ext4) from the "
                "recovery shell.",
                "If errors persist, the drive may be failing "
                "— replace it; software repair cannot fix "
                "physical damage.",
            ],
        })

    disks = checks.get("disks")
    if disks and disks["status"] == "critical":
        issues.append({
            "id": "failing-disk",
            "title": "Failing disk (SMART)",
            "severity": "critical",
            "evidence": disks["detail"],
            "explanation": "SMART reports a failing drive. "
                           "This is hardware failure: no "
                           "software repair can fix it.",
            "repairs": [],
            "manual_steps": [
                "Back up everything immediately.",
                "Replace the drive; restore from backup.",
            ],
        })

    backup = checks.get("backup")
    if backup and backup["status"] == "warning":
        issues.append({
            "id": "backup-overdue",
            "title": "Backup overdue or missing",
            "severity": "warning",
            "evidence": backup["detail"],
            "explanation": "No recent verified backup means "
                           "no safe rollback point for "
                           "updates or repairs.",
            "repairs": ["open-backup"],
        })

    updates = checks.get("updates")
    lock = None
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_updates import engine as upd  # noqa: PLC0415
        lock = (upd.overview().get("lock") or {})
    except Exception:  # noqa: BLE001
        lock = None
    if lock and lock.get("held"):
        issues.append({
            "id": "update-interrupted",
            "title": "Package manager lock held / update may "
                     "have been interrupted",
            "severity": "warning",
            "evidence": str(lock)[:300],
            "explanation": "Another apt/dpkg process holds "
                           "the lock, or a previous update "
                           "was interrupted. Wait for the "
                           "running operation to finish; if "
                           "stale, `dayo-updates repair` "
                           "reconfigures pending packages.",
            "repairs": ["repair-packages"],
        })
    elif updates and updates["status"] == "warning":
        issues.append({
            "id": "pending-security-updates",
            "title": "Security updates pending",
            "severity": "warning",
            "evidence": updates["evidence"],
            "explanation": updates["detail"],
            "repairs": ["open-updates"],
        })

    net = checks.get("network")
    if net and net["status"] == "warning":
        issues.append({
            "id": "network-down",
            "title": "Network interfaces down",
            "severity": "warning",
            "evidence": net["detail"],
            "explanation": "No interface is up. Recovery "
                           "here is guidance, not automation.",
            "repairs": [],
            "manual_steps": [
                "Check the cable or Wi-Fi in Settings → "
                "Connections.",
                "Restart NetworkManager from a terminal if "
                "needed: sudo systemctl restart NetworkManager",
            ],
        })

    boot = checks.get("boot")
    if boot and boot["status"] == "warning":
        issues.append({
            "id": "boot-errors",
            "title": "Boot errors in journal",
            "severity": "warning",
            "evidence": boot["detail"],
            "explanation": "Error-severity journal lines "
                           "this boot — often a service that "
                           "failed early. Diagnostics shows "
                           "the lines.",
            "repairs": [],
            "manual_steps": [
                "Open Diagnostics → Boot logs and search "
                "for 'failed'.",
            ],
        })

    for issue in issues:
        issue.setdefault("manual_steps", [])
    return {"checks": checks, "issues": issues,
            "detected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                         time.gmtime())}


# ------------------------------------------------------------------ #
# Recovery points: bounded copies of user-readable config files.

_RECOVERY_POINT_MAX_FILES = 200
_RECOVERY_POINT_MAX_BYTES = 50 * 1024 * 1024


def create_recovery_point(files, label="pre-repair"):
    """Copy the given config files into a timestamped point.

    Only files the user can read are copied; unreadable ones
    are listed as skipped (admin files need the Backup
    Manager's system backups — never silently skipped-over
    claims)."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    safe_label = "".join(c if c.isalnum() or c in "-_" else "-"
                         for c in label)[:40] or "repair"
    point = _cfg.data_home() / "recovery-points" / f"{stamp}-{safe_label}"
    point.mkdir(parents=True, exist_ok=True, mode=0o700)
    copied, skipped, total = [], [], 0
    for raw in files:
        src = Path(raw)
        try:
            if not src.is_file() or src.stat().st_size > \
                    _RECOVERY_POINT_MAX_BYTES:
                skipped.append(str(src))
                continue
            if len(copied) >= _RECOVERY_POINT_MAX_FILES:
                skipped.append(str(src))
                continue
            dest = point / src.name
            shutil.copy2(src, dest)
            copied.append(str(src))
            total += src.stat().st_size
        except OSError:
            skipped.append(str(src))
    manifest = {"created": stamp, "label": label,
                "copied": copied, "skipped": skipped,
                "bytes": total, "path": str(point)}
    (point / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n")
    return manifest


def list_recovery_points():
    base = _cfg.data_home() / "recovery-points"
    if not base.is_dir():
        return []
    out = []
    for entry in sorted(base.iterdir(), key=lambda p: p.name,
                        reverse=True):
        manifest = entry / "manifest.json"
        if manifest.is_file():
            try:
                out.append(json.loads(manifest.read_text()))
                continue
            except Exception:  # noqa: BLE001
                pass
        out.append({"path": str(entry), "label": entry.name,
                    "copied": [], "skipped": []})
    return out


# ------------------------------------------------------------------ #
# Repair allowlist: id -> fixed argv (admin repairs via pkexec).

REPAIRS = {
    "repair-packages": {
        "label": "Repair package state (dpkg --configure -a + "
                 "apt-get -f install, via Update Center repair)",
        "admin": True,
        "argv": None,  # delegated: dayo-updates repair (pkexec)
        "delegate": "dayo-updates repair",
    },
    "restart-failed-services": {
        "label": "Reset failed-state markers (user services)",
        "admin": False,
        "argv": ["systemctl", "--user", "reset-failed"],
        "note": "Resets failed state; units are not force-"
                "started silently — check Diagnostics for "
                "why they failed.",
    },
    "reclaim-cache": {
        "label": "Measure + reclaim cache/temp (maintenance "
                 "tasks, dry-run first)",
        "admin": False,
        "argv": None,
        "delegate": "maintenance tmp-clean + app-cache-clean",
    },
    "open-backup": {
        "label": "Open Dayo Backup & Recovery",
        "admin": False, "argv": ["dayo-backup-manager"],
    },
    "open-updates": {
        "label": "Open Dayo Update Center",
        "admin": False, "argv": ["dayo-update-center"],
    },
}

_CONFIG_FILES = (
    "/etc/fstab", "/etc/hosts", "/etc/apt/sources.list",
)


def repair_plan(issue_id, report=None):
    report = report or detect()
    issue = next((i for i in report["issues"]
                  if i["id"] == issue_id), None)
    if issue is None:
        raise RecoveryError(f"issue {issue_id!r} not detected")
    repairs = []
    for rid in issue.get("repairs", []):
        spec = REPAIRS.get(rid)
        if spec:
            repairs.append({"id": rid, **spec})
    return {"issue": issue, "repairs": repairs,
            "recovery_point_files": list(_CONFIG_FILES)}


def execute(issue_id, repair_id, *, confirm=False, config=None,
            runner=None, launcher=None):
    """Run one allowlisted repair for a detected issue.

    Flow: confirm → recovery point → execute → re-detect to
    verify → recovery log. Verification re-runs detection;
    success = the issue no longer appears.
    """
    if not confirm:
        raise RecoveryError(
            "recovery requires explicit confirmation")
    run_ = runner or _default_runner
    report = detect(config=config, runner=run_)
    planned = repair_plan(issue_id, report)
    repair = next((r for r in planned["repairs"]
                   if r["id"] == repair_id), None)
    if repair is None:
        raise RecoveryError(
            f"repair {repair_id!r} is not offered for "
            f"issue {issue_id!r}")
    point = create_recovery_point(
        planned["recovery_point_files"],
        label=f"pre-{repair_id}")
    result = {"issue": issue_id, "repair": repair_id,
              "recovery_point": point["path"],
              "skipped_files": point["skipped"]}
    if repair.get("delegate") == "dayo-updates repair":
        rc, out, err = run_(
            ["pkexec", "/usr/bin/dayo-updates", "repair",
             "--yes"])
        result.update({"returncode": rc,
                       "output": (out + err)[-1000:]})
    elif repair.get("delegate"):
        from . import tasks as _tasks
        cleaned = []
        for tid in ("tmp-clean", "app-cache-clean"):
            cleaned.append(_tasks.run(
                tid, confirm=True, config=config, runner=run_))
        result.update({"delegate_results": cleaned,
                       "returncode": 0})
    elif repair.get("argv"):
        argv = repair["argv"]
        if repair.get("admin"):
            rc, out, err = run_(["pkexec"] + argv)
        else:
            def _default_launch(a):
                proc = subprocess.Popen(
                    a, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True)
                return proc.pid
            launch = launcher or _default_launch
            try:
                out_res = launch(argv)
                rc = 0
                result["launch_result"] = str(out_res)[:200]
            except Exception as exc:  # noqa: BLE001
                rc, out, err = 1, "", str(exc)
                result.update({"returncode": rc, "output": err})
                _record({**result, "verified": False})
                return result
            out, err = "", ""
        result.update({"returncode": rc,
                       "output": (out + err)[-1000:]})
    else:
        result["returncode"] = 0
    # Verify: re-detect and check the issue is gone.
    after = detect(config=config, runner=run_)
    still = any(i["id"] == issue_id for i in after["issues"])
    result["verified"] = not still
    result["issue_still_present"] = still
    _record(result)
    return result
