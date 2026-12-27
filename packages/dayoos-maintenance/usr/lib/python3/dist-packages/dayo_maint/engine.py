"""Dayo Maintenance & Recovery engine façade (Phase 19).

Coordinates health, maintenance tasks, recovery, boot
inspection, diagnostics, crash reports, lifecycle, kernel
and storage inventories, scheduling and notifications.
Every mutating operation funnels through `run_task` /
`execute_repair`, which enforce confirmation and record
history. AI explanation (Phase 17) is strictly read-only:
it may explain reports, it may never trigger repairs.
"""

import json
import time
from pathlib import Path

from . import (boot, config as _cfg, crash, diagnostics,
               health, kernel, lifecycle, notify, recovery,
               scheduler, storage, tasks)

ENGINE_NAME = "dayo-maintenance"
ENGINE_VERSION = "1.0.0"


class EngineError(Exception):
    pass


# ------------------------------------------------------------------ #
# History (user-side JSONL; admin runs land in the root log).

def _history_path():
    return _cfg.data_home() / "maintenance-history.jsonl"


def record_history(entry):
    path = _history_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime()), **entry}
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def history(limit=100):
    user_entries = []
    path = _history_path()
    if path.is_file():
        try:
            for line in path.read_text(
                    errors="replace").splitlines():
                try:
                    user_entries.append(json.loads(line))
                except Exception:  # noqa: BLE001
                    continue
        except OSError:
            pass
    merged = user_entries + tasks.root_history(limit)
    merged.sort(key=lambda e: e.get("ts", ""), reverse=True)
    return merged[:limit]


# ------------------------------------------------------------------ #
# Health center

def health_overview(config=None, runner=None,
                    record=True):
    cfg = config or _cfg.load_config()
    checks = health.run_checks(config=cfg, runner=runner)
    summary = health.summarize(checks)
    if record:
        health.record(checks)
        notify.notify_from_health(checks, config=cfg,
                                  runner=runner)
    counts = summary.get("counts", {})
    return {"checks": checks, "summary": summary,
            "detail": f"{counts.get('healthy', 0)} healthy, "
                      f"{counts.get('warning', 0)} warning, "
                      f"{counts.get('critical', 0)} critical, "
                      f"{counts.get('unknown', 0)} unknown, "
                      f"{counts.get('not_supported', 0)} not "
                      f"supported (no aggregate score — "
                      f"statuses only)"}


def health_history(limit=50):
    return health.history(limit=limit)


# ------------------------------------------------------------------ #
# Maintenance tasks

def list_tasks():
    return tasks.list_tasks()


def plan_task(task_id, config=None, runner=None):
    return tasks.plan(task_id, config=config, runner=runner)


def run_task(task_id, *, confirm=False, dry_run=False,
             config=None, runner=None, admin_runner=None):
    cfg = config or _cfg.load_config()
    result = tasks.run(task_id, confirm=confirm,
                       dry_run=dry_run, config=cfg,
                       runner=runner,
                       admin_runner=admin_runner)
    reclaimed = result.get("reclaimed_bytes") or 0
    # Measure reclaim for report-shaped tasks too.
    record_history({
        "task": task_id,
        "executed": result.get("executed") is True,
        "dry_run": bool(dry_run),
        "via": result.get("via", "user"),
        "reclaimed_bytes": reclaimed,
        "returncode": result.get("returncode"),
        "error": (result.get("stderr") or "")[:300] or None,
    })
    return result


def reclaimable(config=None, runner=None):
    return tasks.plan("temp-reclaim-report", config=config,
                      runner=runner)


# ------------------------------------------------------------------ #
# Recovery

def detect_issues(config=None, runner=None):
    return recovery.detect(config=config, runner=runner)


def recovery_plan(issue_id, config=None, runner=None):
    return recovery.repair_plan(
        issue_id, recovery.detect(config=config,
                                   runner=runner))


def execute_repair(issue_id, repair_id, *, confirm=False,
                   config=None, runner=None):
    result = recovery.execute(
        issue_id, repair_id, confirm=confirm, config=config,
        runner=runner)
    record_history({"task": f"recovery:{repair_id}",
                    "issue": issue_id,
                    "executed": True,
                    "verified": result.get("verified"),
                    "recovery_point":
                        result.get("recovery_point")})
    return result


def recovery_points():
    return recovery.list_recovery_points()


def recovery_log(limit=50):
    return recovery.recovery_log(limit=limit)


def verify_backups(config=None, runner=None):
    cfg = config or _cfg.load_config()
    dests = health.backup_destinations(cfg)
    return tasks.verify_backups(dests, runner=runner)


# ------------------------------------------------------------------ #
# Boot

def boot_status():
    info = boot.inspect()
    info["snippet"] = boot.grub_snippet_status()
    return info


def boot_repair_plan(device):
    return boot.repair_plan(device)


def execute_boot_repair(device, *, confirm=False,
                        runner=None):
    result = boot.execute_repair(device, confirm=confirm,
                                 runner=runner)
    record_history({"task": "boot-repair", "device": device,
                    "executed": True,
                    "ok": result.get("ok")})
    return result


# ------------------------------------------------------------------ #
# Diagnostics / crash / lifecycle / kernel / storage

def diagnostics_report(**kwargs):
    return diagnostics.build_report(**kwargs)


def export_diagnostics(path, **kwargs):
    kwargs.setdefault("redact", True)
    return diagnostics.export_report(path, **kwargs)


def crash_overview(runner=None):
    return crash.collect(runner=runner)


def lifecycle_overview(runner=None):
    return lifecycle.overview(runner=runner)


def kernel_overview(runner=None):
    return kernel.overview(runner=runner)


def storage_overview(runner=None):
    return storage.overview(runner=runner)


# ------------------------------------------------------------------ #
# Scheduler

def scheduler_status(runner=None):
    status = scheduler.timer_status(runner=runner)
    status["previous_next"] = scheduler.previous_next(
        runner=runner)
    status["shipped"] = scheduler.shipped_templates()
    return status


def run_scheduled(preset, config=None, runner=None):
    def _record(record):
        record_history({"task": f"scheduled:{preset}",
                        "executed": not record.get("skipped"),
                        "results": record.get("results")})
    return scheduler.run_scheduled(
        preset, config=config, runner=runner,
        recorder=_record)


# ------------------------------------------------------------------ #
# AI explanation (read-only; Phase 17). Suggestions are
# returned as text for the user — never executed here.

def explain_with_ai(topic, payload):
    """Ask Dayo AI (Phase 17) to explain a report section.

    Delegates to the AI engine's status/explain surface if
    importable; returns None with the reason when AI is
    disabled/unavailable/cloud-off. The result is text
    only — repair execution always requires the normal
    confirm flow in this engine.
    """
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_ai import engine as ai  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Dayo AI unavailable: {exc}"}
    try:
        return _explain_with_ai_inner(ai, topic, payload)
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}


def _explain_with_ai_inner(ai, topic, payload):
    # Phase 17 API: Assistant class with status_report()/ask().
    assistant = ai.Assistant()
    report = assistant.status_report()
    usable = [p for p in report.get("providers", [])
              if p.get("enabled") and p.get("available")]
    if not usable:
        return {"available": False,
                "detail": "No Dayo AI provider is enabled "
                          "and reachable — built-in "
                          "explanations (Diagnostics) are "
                          "used instead."}
    prompt = (
        f"Explain this Dayo OS {topic} finding for the "
        f"user in plain language. Do not suggest running "
        f"any command; describe what it means and what "
        f"the user can review:\n"
        + json.dumps(payload, default=str)[:4000])
    result = assistant.ask(prompt)
    if isinstance(result, dict):
        answer = (result.get("answer") or result.get("text")
                  or result.get("content") or "")
    else:
        answer = str(result)
    return {"available": bool(answer), "explanation": answer,
            "note": "AI text only — no action was taken. "
                    "Repairs require confirmation in "
                    "Maintenance Center."}


def overview(config=None, runner=None):
    health_data = health_overview(config=config,
                                  runner=runner, record=False)
    return {
        "engine": ENGINE_NAME,
        "version": ENGINE_VERSION,
        "health": health_data,
        "scheduler": scheduler_status(runner=runner),
        "recovery_issues": len(
            recovery.detect(config=config,
                            runner=runner)["issues"]),
        "history_entries": len(history(20)),
        "detail": "Dayo Maintenance & Recovery — measured "
                  "statuses only; repairs are confirmed "
                  "and verified.",
    }
