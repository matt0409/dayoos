"""Maintenance scheduler for Dayo OS (Phase 19).

Real systemd **user** timers — created under
~/.config/systemd/user/ — so scheduling works with the
desktop closed and survives reboot (logind lingering is
*not* required for user instances started at login; timers
fire while the user session exists... note: to run truly
headless, the user installer uses `loginctl enable-linger`
guidance in docs; we never silently linger).

Presets execute `dayo-maintenance run-scheduled <preset>`
as a low-priority oneshot (Nice=10, idle I/O). Only
auto_safe tasks run from presets (see tasks.TASKS); admin
tasks are excluded from automatic presets by design.

Shipped unit templates live in
/usr/share/dayoos/maintenance/systemd/; `install_units`
copies+enables them after daemon-reload.
"""

import json
import shutil
import time
from pathlib import Path

from . import config as _cfg
from .tasks import _default_runner, TASKS

PRESETS = ("daily", "weekly", "monthly")
UNIT_PREFIX = "dayo-maintenance-"
TEMPLATE_DIR = Path("/usr/share/dayoos/maintenance/systemd")


class SchedulerError(Exception):
    pass


def _user_units_dir():
    return Path.home() / ".config" / "systemd" / "user"


def _service_unit(preset):
    return f"{UNIT_PREFIX}{preset}.service"


def _timer_unit(preset):
    return f"{UNIT_PREFIX}{preset}.timer"


def _schedule_values(cfg, preset):
    """Flat config shape: scheduler.{preset}_at / weekly_day /
    monthly_day (see config.DEFAULT_CONFIG)."""
    section = cfg.get("scheduler", {}) or {}
    if preset == "daily":
        return section.get("daily_at", "03:00"), None
    if preset == "weekly":
        return (section.get("weekly_at", "03:30"),
                section.get("weekly_day", "Sun"))
    return section.get("monthly_at", "04:00"), str(
        section.get("monthly_day", 1))


def render_timer(preset, cfg):
    time_value, extra = _schedule_values(cfg, preset)
    if preset == "daily":
        on_cal = f"daily {time_value}"
    elif preset == "weekly":
        on_cal = f"{extra} {time_value}"
    else:
        on_cal = f"*-*-{int(extra):02d} {time_value}"
    return (
        "[Unit]\n"
        f"Description=Dayo maintenance ({preset}) timer\n"
        "\n"
        "[Timer]\n"
        f"OnCalendar={on_cal}\n"
        "RandomizedDelaySec=10min\n"
        "Persistent=true\n"
        f"Unit={_service_unit(preset)}\n"
        "\n"
        "[Install]\n"
        "WantedBy=timers.target\n"
    )


def render_service(preset):
    return (
        "[Unit]\n"
        f"Description=Dayo maintenance ({preset} preset)\n"
        "After=network-online.target\n"
        "Wants=network-online.target\n"
        "\n"
        "[Service]\n"
        "Type=oneshot\n"
        f"ExecStart=/usr/bin/dayo-maintenance run-scheduled {preset}\n"
        "Nice=10\n"
        "IOSchedulingClass=idle\n"
        "CPUWeight=10\n"
        "\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def preset_tasks(preset, cfg):
    """Tasks enabled for scheduled runs (auto_safe only).

    The enabled-task map lives at cfg["tasks"] (task id ->
    bool) in the Phase 19 config; the preset only gates
    *when* they run. Admin tasks are excluded from
    automatic execution even if enabled there."""
    enabled_map = cfg.get("tasks", {}) or {}
    return [t for t, on in enabled_map.items()
            if on and t in TASKS and TASKS[t].get("auto_safe")]


def install_units(preset, config=None, runner=None):
    """Write units, daemon-reload, enable the timer."""
    if preset not in PRESETS:
        raise SchedulerError(f"unknown preset {preset!r}")
    cfg = config or _cfg.load_config()
    run = runner or _default_runner
    if not shutil.which("systemctl"):
        raise SchedulerError("systemctl not found")
    units_dir = _user_units_dir()
    units_dir.mkdir(parents=True, exist_ok=True)
    (units_dir / _timer_unit(preset)).write_text(
        render_timer(preset, cfg))
    (units_dir / _service_unit(preset)).write_text(
        render_service(preset))
    rc, out, err = run(["systemctl", "--user",
                        "daemon-reload"])
    if rc != 0:
        raise SchedulerError(
            f"daemon-reload failed: {(err or out)[:300]}")
    rc, out, err = run(["systemctl", "--user", "enable",
                        "--now", _timer_unit(preset)])
    if rc != 0:
        raise SchedulerError(
            f"timer enable failed: {(err or out)[:300]}")
    _cfg.save_config(cfg)
    return {"preset": preset, "installed": True,
            "timer": _timer_unit(preset),
            "service": _service_unit(preset),
            "on_calendar": _schedule_values(cfg, preset)[0],
            "tasks": preset_tasks(preset, cfg)}


def uninstall_units(preset, runner=None):
    if preset not in PRESETS:
        raise SchedulerError(f"unknown preset {preset!r}")
    run = runner or _default_runner
    if shutil.which("systemctl"):
        run(["systemctl", "--user", "disable", "--now",
             _timer_unit(preset)])
    for name in (_timer_unit(preset), _service_unit(preset)):
        target = _user_units_dir() / name
        if target.exists():
            target.unlink()
    if shutil.which("systemctl"):
        run(["systemctl", "--user", "daemon-reload"])
    return {"preset": preset, "installed": False}


def timer_status(runner=None):
    run = runner or _default_runner
    if not shutil.which("systemctl"):
        return {"available": False, "timers": {}}
    rc, out, err = run(
        ["systemctl", "--user", "list-timers", "--all",
         "--no-pager"])
    timers = {}
    if rc == 0:
        for line in out.splitlines():
            for preset in PRESETS:
                if _timer_unit(preset) in line:
                    timers[preset] = {"line": line.strip()}
    enabled = {}
    for preset in PRESETS:
        target = _user_units_dir() / _timer_unit(preset)
        enabled[preset] = target.is_file()
    return {"available": True, "installed": enabled,
            "timers": timers,
            "detail": f"{len(timers)} timer(s) listed"}


def previous_next(runner=None):
    """Best-effort last/next trigger per preset from
    `systemctl --user list-timers` output columns."""
    status = timer_status(runner=runner)
    parsed = {}
    for preset, info in (status.get("timers") or {}).items():
        line = info.get("line", "")
        parts = line.split()
        # Columns: NEXT LEFT LAST PASSED UNIT ACTIVATES ...
        parsed[preset] = {
            "next": " ".join(parts[0:2]) if len(parts) > 1 else "",
            "last": " ".join(parts[2:4]) if len(parts) > 3 else "",
            "raw": line,
        }
    return {"presets": parsed,
            "detail": "parsed from systemctl --user "
                      "list-timers"}


def set_preset_enabled(preset, enabled, config=None,
                       runner=None):
    cfg = config or _cfg.load_config()
    cfg.setdefault("scheduler", {})
    cfg["scheduler"][f"{preset}_enabled"] = bool(enabled)
    _cfg.save_config(cfg)
    if enabled:
        return install_units(preset, config=cfg, runner=runner)
    return uninstall_units(preset, runner=runner)


def pause(preset, runner=None):
    """Stop the timer without deleting units/config."""
    run = runner or _default_runner
    if not shutil.which("systemctl"):
        raise SchedulerError("systemctl not found")
    rc, out, err = run(["systemctl", "--user", "stop",
                        _timer_unit(preset)])
    return {"preset": preset, "paused": rc == 0,
            "output": (out + err)[:300]}


def resume(preset, runner=None):
    run = runner or _default_runner
    if not shutil.which("systemctl"):
        raise SchedulerError("systemctl not found")
    rc, out, err = run(["systemctl", "--user", "start",
                        _timer_unit(preset)])
    return {"preset": preset, "resumed": rc == 0,
            "output": (out + err)[:300]}


def run_scheduled(preset, config=None, runner=None,
                  recorder=None):
    """Execute a preset's auto_safe tasks (timer entry
    point). Records history via recorder (engine) or a
    local JSONL fallback; never runs admin tasks."""
    if preset not in PRESETS:
        raise SchedulerError(f"unknown preset {preset!r}")
    from . import tasks as _tasks
    cfg = config or _cfg.load_config()
    section = cfg.get("scheduler", {}) or {}
    if not section.get(f"{preset}_enabled"):
        record = {"preset": preset, "skipped": True,
                  "reason": "preset disabled in config"}
        _record_local(record)
        return record
    results = []
    for task_id in preset_tasks(preset, cfg):
        try:
            result = _tasks.run(task_id, confirm=True,
                                config=cfg, runner=runner)
            results.append({"task": task_id,
                            "executed": result.get("executed"),
                            "reclaimed_bytes": result.get(
                                "reclaimed_bytes")})
        except Exception as exc:  # noqa: BLE001
            # One failing task must not stop the preset.
            results.append({"task": task_id, "executed": False,
                            "error": str(exc)[:300]})
    record = {"preset": preset, "skipped": False,
              "results": results,
              "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                  time.gmtime())}
    if recorder:
        recorder(record)
    else:
        _record_local(record)
    return record


def _record_local(record):
    path = _cfg.data_home() / "maintenance-history.jsonl"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as fh:
            fh.write(json.dumps(record) + "\n")
    except OSError:
        pass


def shipped_templates():
    out = []
    if TEMPLATE_DIR.is_dir():
        for path in sorted(TEMPLATE_DIR.iterdir()):
            out.append(str(path))
    return {"dir": str(TEMPLATE_DIR), "files": out,
            "detail": ("reference templates installed with "
                       "dayoos-maintenance; per-user units "
                       "are generated under "
                       "~/.config/systemd/user/")}
