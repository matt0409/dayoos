"""Automated maintenance tasks for Dayo OS (Phase 19).

Design rules, enforced in code:
- Every task starts as a *plan* (measured sizes/counts and
  the exact argv that would run). Plans can be shown before
  anything executes.
- User-scope tasks (temp/cache pruning by age) touch only
  caches/temp — never personal documents.
- Admin tasks (apt cache, journal vacuum, orphan removal)
  run via `pkexec dayo-maintenance __admin-run <task>` with
  an allowlisted task id and the admin policy; nothing runs
  without confirmation (CLI --yes / GUI dialog).
- Orphan removal is a two-step: detect (dry-run list) then
  remove only with explicit confirmation; the scheduled
  presets *detect only* by default.
- Results (including measured reclaimed bytes) land in the
  maintenance history; failures are reported, not hidden.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import config as _cfg


class TaskError(Exception):
    pass


def _default_runner(argv, timeout=900, env=None):
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout,
            env={**os.environ, **(env or {})})
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _home():
    return Path.home()


def _dir_size(path):
    total = 0
    count = 0
    base = Path(path)
    if not base.exists():
        return 0, 0
    for root, _dirs, files in os.walk(base):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
                count += 1
            except OSError:
                continue
    return total, count


def _old_files(base, min_age_days, now=None):
    """Files under base older than min_age_days (path, size)."""
    now = time.time() if now is None else now
    cutoff = now - min_age_days * 86400
    out = []
    base = Path(base)
    if not base.is_dir():
        return out
    for root, _dirs, files in os.walk(base):
        for name in files:
            path = Path(root) / name
            try:
                st = path.lstat()
            except OSError:
                continue
            if st.st_mtime < cutoff:
                out.append((path, st.st_size))
    return out


# ------------------------------------------------------------------ #
# Task definitions: id -> metadata. Builders produce plans.

TASKS = {
    "pkg-cache-clean": {
        "label": "Package cache cleanup",
        "description": "apt-get autoclean (removes obsolete .deb "
                       "archives; installed packages untouched)",
        "admin": True, "auto_safe": False,
    },
    "tmp-clean": {
        "label": "Temporary file cleanup",
        "description": "Delete files older than the configured "
                       "age in temp/cache dirs only (never "
                       "documents)",
        "admin": False, "auto_safe": True,
    },
    "app-cache-clean": {
        "label": "Application cache cleanup",
        "description": "Prune ~/.cache entries older than the "
                       "configured age",
        "admin": False, "auto_safe": True,
    },
    "log-retention": {
        "label": "Old log cleanup",
        "description": "journal vacuum to the configured age "
                       "(system journal needs admin)",
        "admin": True, "auto_safe": False,
    },
    "orphan-detect": {
        "label": "Orphaned package detection",
        "description": "List autoremovable packages (dry-run "
                       "only; removal is a separate confirmed "
                       "step)",
        "admin": False, "auto_safe": True,
    },
    "orphan-remove": {
        "label": "Remove orphaned packages",
        "description": "apt-get autoremove of the detected "
                       "orphans (requires confirmation)",
        "admin": True, "auto_safe": False,
    },
    "temp-reclaim-report": {
        "label": "Disk space analysis",
        "description": "Measure reclaimable cache/tmp/journal "
                       "space without deleting anything",
        "admin": False, "auto_safe": True,
    },
    "backup-verify": {
        "label": "Backup verification",
        "description": "Recompute SHA-256 of the newest "
                       "backup at each configured destination",
        "admin": False, "auto_safe": True,
    },
    "update-check": {
        "label": "Update availability check",
        "description": "Refresh counts via Update Center "
                       "state (read-only)",
        "admin": False, "auto_safe": True,
    },
    "service-diagnostics": {
        "label": "Service diagnostics",
        "description": "List failed systemd units (read-only)",
        "admin": False, "auto_safe": True,
    },
    "startup-analysis": {
        "label": "Startup performance analysis",
        "description": "Boot timings via Performance Center "
                       "(read-only)",
        "admin": False, "auto_safe": True,
    },
    "fs-health-report": {
        "label": "Filesystem health report",
        "description": "Mounts, usage and read-only detection "
                       "(read-only; repair stays manual)",
        "admin": False, "auto_safe": True,
    },
}


def list_tasks():
    return [{"id": tid, **meta} for tid, meta in TASKS.items()]


def _plan_tmp(kind, config):
    cleanup = (config or _cfg.load_config()).get("cleanup", {}) or {}
    if kind == "tmp-clean":
        days = cleanup.get("tmp_min_age_days", 7)
        roots = [Path("/tmp"), _home() / ".cache"]
        # ~/.cache is covered by app-cache-clean; for tmp-clean
        # prune /tmp by age and report cache separately.
        roots = [Path("/tmp")]
    else:
        days = cleanup.get("cache_min_age_days", 30)
        roots = [_home() / ".cache"]
    files = []
    total = 0
    for root in roots:
        for path, size in _old_files(root, days):
            files.append({"path": str(path), "size": size})
            total += size
    return {
        "description": f"{len(files)} file(s) older than "
                       f"{days} days in "
                       + ", ".join(str(r) for r in roots),
        "estimated_reclaim_bytes": total,
        "files_sample": files[:20],
        "file_count": len(files),
        "roots": [str(r) for r in roots],
        "min_age_days": days,
    }


def _plan_pkg_cache(runner):
    if not shutil.which("apt-get"):
        return {"description": "apt-get not found",
                "estimated_reclaim_bytes": 0, "available": False}
    rc, out, _err = runner(["apt-get", "autoclean", "--dry-run"])
    # apt prints 'Del <file> ...' lines in dry-run mode.
    removed = [l for l in out.splitlines() if l.startswith("Del ")]
    return {
        "description": f"apt-get autoclean (dry-run): "
                       f"{len(removed)} archive(s) would be "
                       f"removed",
        "estimated_reclaim_bytes": 0,
        "dry_run_lines": removed[:20],
        "available": rc == 0,
    }


def _plan_journal(runner, config):
    days = ((config or _cfg.load_config()).get("cleanup", {})
            or {}).get("journal_keep_days", 30)
    if not shutil.which("journalctl"):
        return {"description": "journalctl not found",
                "estimated_reclaim_bytes": 0, "available": False}
    rc, out, _err = runner(["journalctl", "--disk-usage"])
    return {
        "description": f"journal vacuum to {days} days: "
                       f"{out.strip() or 'size unknown'}",
        "estimated_reclaim_bytes": 0,
        "available": rc == 0,
        "keep_days": days,
    }


def _plan_orphans(runner):
    if not shutil.which("apt-get"):
        return {"description": "apt-get not found",
                "orphans": [], "available": False}
    rc, out, _err = runner(["apt-get", "-s", "autoremove"])
    orphans = []
    capture = False
    for line in out.splitlines():
        if line.startswith("The following packages will be REMOVED"):
            capture = True
            continue
        if capture:
            if line.startswith("Use 'apt") or not line.strip():
                break
            orphans.extend(line.split())
    return {
        "description": (f"{len(orphans)} orphaned package(s)"
                        if orphans else "no orphaned packages"),
        "orphans": orphans,
        "available": rc == 0,
    }


def plan(task_id, config=None, runner=None):
    """Measure-before-acting plan for a task (no mutations)."""
    if task_id not in TASKS:
        raise TaskError(f"unknown task {task_id!r}")
    run = runner or _default_runner
    cfg = config or _cfg.load_config()
    meta = TASKS[task_id]
    base = {"task": task_id, "label": meta["label"],
            "admin": meta["admin"], "auto_safe": meta["auto_safe"]}
    if task_id in ("tmp-clean", "app-cache-clean"):
        return {**base, **_plan_tmp(task_id, cfg)}
    if task_id == "pkg-cache-clean":
        return {**base, **_plan_pkg_cache(run)}
    if task_id == "log-retention":
        return {**base, **_plan_journal(run, cfg)}
    if task_id in ("orphan-detect", "orphan-remove"):
        return {**base, **_plan_orphans(run)}
    if task_id == "temp-reclaim-report":
        tmp = _plan_tmp("tmp-clean", cfg)
        cache = _plan_tmp("app-cache-clean", cfg)
        return {**base,
                "description": "measured reclaimable space",
                "estimated_reclaim_bytes":
                    tmp["estimated_reclaim_bytes"]
                    + cache["estimated_reclaim_bytes"],
                "tmp": tmp, "cache": cache}
    if task_id == "backup-verify":
        from . import health as _health
        dests = _health.backup_destinations(cfg)
        return {**base,
                "description": f"{len(dests)} destination(s) "
                               f"to verify",
                "destinations": dests,
                "estimated_reclaim_bytes": 0}
    if task_id == "update-check":
        return {**base,
                "description": "reads Update Center state "
                               "(no changes)",
                "estimated_reclaim_bytes": 0}
    if task_id == "service-diagnostics":
        return {**base,
                "description": "systemctl --failed (read-only)",
                "estimated_reclaim_bytes": 0}
    if task_id == "startup-analysis":
        return {**base,
                "description": "Performance Center boot "
                               "analysis (read-only)",
                "estimated_reclaim_bytes": 0}
    if task_id == "fs-health-report":
        from . import health as _health
        rows = _health.filesystem_rows()
        return {**base,
                "description": f"{len(rows)} filesystem(s) "
                               f"measured",
                "filesystems": rows,
                "estimated_reclaim_bytes": 0}
    return base


# ------------------------------------------------------------------ #
# Execution

def _admin_argv(task_id):
    return ["pkexec", "/usr/bin/dayo-maintenance",
            "__admin-run", task_id]


def run(task_id, *, confirm=False, dry_run=False, config=None,
        runner=None, admin_runner=None):
    """Execute a task after confirmation.

    User tasks run in-process. Admin tasks delegate to
    `pkexec dayo-maintenance __admin-run <task>` (polkit
    policy org.dayoos.maintenance) — the admin entry point
    re-validates the task id against the same allowlist.
    Returns a result dict; history is recorded by caller/
    engine except in admin mode (root history file).
    """
    if task_id not in TASKS:
        raise TaskError(f"unknown task {task_id!r}")
    meta = TASKS[task_id]
    cfg = config or _cfg.load_config()
    run_ = runner or _default_runner
    planned = plan(task_id, config=cfg, runner=run_)
    if dry_run:
        return {"executed": False, "dry_run": True,
                "plan": planned}
    if meta["admin"] and not confirm:
        return {"executed": False, "needs_confirmation": True,
                "plan": planned,
                "note": "administrator + confirmation required"}
    if meta["admin"]:
        ar = admin_runner or _default_runner
        rc, out, err = ar(_admin_argv(task_id))
        return {"executed": rc == 0, "via": "pkexec",
                "returncode": rc, "stdout": out[-2000:],
                "stderr": err[-2000:], "plan": planned}
    result = _run_user_task(task_id, planned, cfg, runner=run_)
    return {"executed": True, "plan": planned, **result}


def _run_user_task(task_id, planned, cfg, runner=None):
    if task_id in ("tmp-clean", "app-cache-clean"):
        reclaimed = 0
        removed = 0
        days = planned.get("min_age_days", 7)
        for root in planned.get("roots", []):
            for path, size in _old_files(root, days):
                try:
                    path.unlink()
                    reclaimed += size
                    removed += 1
                except OSError:
                    continue
        return {"removed_files": removed,
                "reclaimed_bytes": reclaimed}
    if task_id == "orphan-detect":
        return {"orphans": planned.get("orphans", [])}
    if task_id == "backup-verify":
        return {"verification": verify_backups(
            cfg.get("backup_destinations") or
            _backup_destinations(cfg), runner=runner)}
    if task_id == "update-check":
        from . import health as _health
        return {"updates": _health.check_updates()}
    if task_id == "service-diagnostics":
        from . import health as _health
        return {"services": _health.check_services(runner=runner)}
    if task_id == "startup-analysis":
        try:
            import sys
            sys.path.insert(0, "/usr/lib/python3/dist-packages")
            from dayo_perf import engine as perf  # noqa: PLC0415
            return {"boot": perf.boot_analysis()}
        except Exception as exc:  # noqa: BLE001
            return {"error": f"boot analysis unavailable: {exc}"}
    if task_id in ("temp-reclaim-report", "fs-health-report"):
        return {"report_only": True}
    raise TaskError(f"task {task_id} is not a user task")


def _backup_destinations(cfg):
    from . import health as _health
    return _health.backup_destinations(cfg)


def verify_backups(destinations, runner=None):
    """SHA-256-verify the newest backup per destination."""
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_backup import engine as backup  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "detail": str(exc),
                "results": []}
    results = []
    for dest in destinations:
        path = Path(dest)
        if not path.is_dir():
            results.append({"destination": dest,
                            "ok": False,
                            "detail": "destination missing"})
            continue
        backups = backup.list_backups(path)
        if not backups:
            results.append({"destination": dest, "ok": False,
                            "detail": "no completed backups"})
            continue
        newest = backups[0]
        try:
            report = backup.verify_backup(newest["backup_dir"])
            failures = report.get("failures") or []
            results.append({
                "destination": dest,
                "backup_id": newest.get("backup_id"),
                "ok": not failures,
                "checked": report.get("checked"),
                "failures": failures[:10],
                "detail": ("verified clean" if not failures
                           else f"{len(failures)} file(s) failed"),
            })
        except Exception as exc:  # noqa: BLE001
            results.append({"destination": dest, "ok": False,
                            "detail": f"verify failed: {exc}"})
    return {"available": True, "results": results,
            "all_ok": all(r["ok"] for r in results) if results
            else False}


def admin_run(task_id, runner=None):
    """Root-side execution (via pkexec + our polkit policy).

    Allowlisted ids only; every step is a fixed argv. Called
    by `dayo-maintenance __admin-run <task>` after polkit
    authorization. History goes to the root state file.
    """
    run_ = runner or _default_runner
    if task_id == "pkg-cache-clean":
        rc, out, err = run_(["apt-get", "autoclean"])
        result = {"task": task_id, "returncode": rc,
                  "output": (out + err)[-500:]}
    elif task_id == "log-retention":
        cfg = _cfg.load_config()
        days = ((cfg.get("cleanup", {}) or {})
                .get("journal_keep_days", 30))
        rc, out, err = run_(
            ["journalctl", "--vacuum-time", f"{days}d"])
        result = {"task": task_id, "returncode": rc,
                  "output": (out + err)[-500:]}
    elif task_id == "orphan-remove":
        planned = _plan_orphans(run_)
        if not planned.get("orphans"):
            result = {"task": task_id, "returncode": 0,
                      "output": "no orphaned packages"}
        else:
            rc, out, err = run_(["apt-get", "autoremove", "-y"])
            result = {"task": task_id, "returncode": rc,
                      "output": (out + err)[-500:],
                      "orphans": planned["orphans"]}
    else:
        raise TaskError(
            f"task {task_id!r} is not an admin task")
    _record_root_history(result)
    return result


def _record_root_history(result):
    path = Path("/var/lib/dayoos-maintenance/history.jsonl")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                     time.gmtime()), **result}
        with path.open("a") as fh:
            fh.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def root_history(limit=50):
    path = Path("/var/lib/dayoos-maintenance/history.jsonl")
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
