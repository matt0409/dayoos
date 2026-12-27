"""Automated system health check (Phase 27 §14).

Synthesis layer: Maintenance Center's individual
checks are reused verbatim (status mapped
healthy→normal) when `dayo_maint` is importable, and
Diagnostics adds native checks those don't cover
(PSI memory pressure, sensor critical thresholds,
journal error volume this boot, crash recency).
Overall status = worst *known* status; unknown and
not_supported checks are listed separately and never
counted as evidence of health. **No numeric score.**
History is persisted (bounded) for trend viewing.
"""

import json
import sys
import time
from pathlib import Path

from . import audit, config as _cfg, logs as _logs, \
    sensors as _sensors, services as _services, \
    sysinfo

MAINT_CHECKS = (
    "check_cpu", "check_ram", "check_storage",
    "check_filesystem", "check_disks", "check_gpu",
    "check_temperatures", "check_battery",
    "check_network", "check_services", "check_boot",
    "check_packages", "check_updates", "check_backup",
    "check_security",
)

STATUS_MAP = {"healthy": "normal", "normal": "normal",
              "warning": "warning",
              "critical": "critical",
              "unknown": "unknown",
              "not_supported": "not_supported"}


class HealthError(Exception):
    pass


def _lazy_module(pkg, mod, dirname):
    try:
        import importlib
        return importlib.import_module(f"{pkg}.{mod}")
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / dirname / "usr" / "lib" \
            / "python3" / "dist-packages"
        if (cand / pkg).is_dir():
            sys.path.insert(0, str(cand))
            try:
                import importlib
                return importlib.import_module(
                    f"{pkg}.{mod}")
            except Exception:  # noqa: BLE001
                return None
    return None


def _maint_checks(runner=None):
    module = _lazy_module("dayo_maint", "health",
                          "dayoos-maintenance")
    if module is None:
        return None, []
    checks = []
    for name in MAINT_CHECKS:
        fn = getattr(module, name, None)
        if fn is None:
            continue
        try:
            raw = fn(runner=runner) \
                if name in ("check_services",
                            "check_boot",
                            "check_packages") \
                else fn()
        except TypeError:
            try:
                raw = fn()
            except Exception:  # noqa: BLE001
                continue
        except Exception:  # noqa: BLE001
            continue
        if isinstance(raw, dict) and "status" in raw:
            checks.append({
                "id": raw.get("id") or name,
                "label": raw.get("label") or name,
                "status": STATUS_MAP.get(raw["status"],
                                          "unknown"),
                "detail": raw.get("detail", ""),
                "evidence": raw.get("evidence", ""),
                "recommendation": raw.get(
                    "recommendation", ""),
                "source": "maintenance-center",
            })
    return module, checks


def native_checks(state=None, runner=None):
    state = state or _cfg.load_state()
    th = state.get("thresholds") or {}
    checks = []
    # PSI memory pressure (native; maint check_ram uses %)
    psi = sysinfo.psi_pressure()
    mem_pressure = (psi.get("pressure") or {}).get(
        "memory")
    if mem_pressure:
        some = (mem_pressure.get("some") or {})
        avg10 = some.get("avg10")
        if avg10 is None:
            status = "unknown"
            detail = "PSI memory line incomplete"
        elif avg10 >= 10:
            status = "critical"
            detail = f"memory pressure some.avg10={avg10}%"
        elif avg10 >= 2:
            status = "warning"
            detail = f"memory pressure some.avg10={avg10}%"
        else:
            status = "normal"
            detail = f"memory pressure some.avg10={avg10}%"
        checks.append({
            "id": "memory_pressure", "label": "Memory pressure (PSI)",
            "status": status, "detail": detail,
            "evidence": json.dumps(some),
            "recommendation": "Close memory-heavy apps or add RAM"
            if status != "normal" else "",
            "source": "kernel-psi"})
    else:
        checks.append({
            "id": "memory_pressure",
            "label": "Memory pressure (PSI)",
            "status": "unknown",
            "detail": psi.get("detail")
            or "PSI unavailable",
            "evidence": "", "recommendation": "",
            "source": "kernel-psi"})
    # OOM kills recorded by kernel
    oom = sysinfo.oom_counters()
    if oom.get("oom_kill") is not None:
        kills = oom["oom_kill"]
        checks.append({
            "id": "oom_events",
            "label": "Out-of-memory kills",
            "status": "warning" if kills else "normal",
            "detail": f"{kills} OOM kill(s) since boot",
            "evidence": f"oom_kill={kills}",
            "recommendation": "Find the memory-hungry "
            "process in Process Manager" if kills else "",
            "source": "proc-vmstat"})
    # Sensor overheat vs vendor crit / config thresholds
    sensors = _sensors.all_sensors()
    hottest = _sensors.hottest_readings(sensors)
    warn_c = th.get("temp_warn_c", 80)
    crit_c = th.get("temp_critical_c", 95)
    if not hottest:
        checks.append({
            "id": "temperatures",
            "label": "Temperatures", "status": "unknown",
            "detail": sensors.get("detail")
            or "no sensor readings",
            "evidence": "", "recommendation": "",
            "source": "hwmon/thermal"})
    else:
        worst = max(hottest, key=lambda r: r["celsius"])
        crit_limit = worst.get("crit_celsius") or crit_c
        if worst["celsius"] >= crit_limit:
            status = "critical"
        elif worst["celsius"] >= warn_c:
            status = "warning"
        else:
            status = "normal"
        checks.append({
            "id": "temperatures",
            "label": "Temperatures", "status": status,
            "detail": f"{worst['label']} "
                      f"{worst['celsius']}C "
                      f"({worst['source']})",
            "evidence": json.dumps(worst),
            "recommendation": "Check cooling/airflow; "
            "sustained high temps throttle performance"
            if status != "normal" else "",
            "source": "hwmon/thermal"})
    # Failed units (direct; maint check_services also runs)
    failed = _services.failed_units(runner=runner)
    if failed.get("available"):
        count = failed.get("failed_count", 0)
        checks.append({
            "id": "failed_services",
            "label": "Failed services",
            "status": "critical" if count else "normal",
            "detail": f"{count} failed unit(s)",
            "evidence": ", ".join(
                u["name"] or "?" for u in
                failed.get("units", [])[:10]),
            "recommendation": "Open Services tab → "
            "unit → logs" if count else "",
            "source": "systemd"})
    # Journal error volume this boot
    journal = _logs.query_journal(
        priority="err", boot=True, lines=200,
        runner=runner)
    if journal.get("available"):
        count = journal.get("count", 0)
        checks.append({
            "id": "boot_errors",
            "label": "Boot/system errors (journal)",
            "status": "warning" if count >= 10
            else "normal",
            "detail": f"{count} error-priority "
                      f"entr(ies) this boot (latest 200)",
            "evidence": "", "recommendation":
            "Logs tab groups recurring errors"
            if count else "",
            "source": "journald"})
    return checks


def run_health_check(state=None, runner=None,
                     save=True):
    state = state or _cfg.load_state()
    _module, maint = _maint_checks(runner=runner)
    native = native_checks(state=state, runner=runner)
    seen = {c["id"] for c in maint}
    checks = list(maint)
    checks += [c for c in native if c["id"] not in seen]
    overall = _cfg.worst_status(
        [c["status"] for c in checks])
    unknown = [c for c in checks
               if c["status"] in ("unknown",
                                  "not_supported")]
    result = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z",
                            time.gmtime()),
        "overall": overall,
        "checks": checks,
        "unknown_checks": [c["id"] for c in unknown],
        "summary": {
            "total": len(checks),
            "normal": sum(1 for c in checks
                          if c["status"] == "normal"),
            "warning": sum(
                1 for c in checks
                if c["status"] == "warning"),
            "critical": sum(
                1 for c in checks
                if c["status"] == "critical"),
            "unknown": len(unknown),
        },
        "score_note": "no numeric score: overall is "
                      "the worst verified status; "
                      "unknowns are listed, not "
                      "averaged away",
        "maintenance_available": _module is not None,
    }
    if save:
        history = read_history()
        history.append(result)
        limit = int(state.get("history_limit") or 200)
        _save_history(history[-limit:])
        audit.record("health.scan", result["overall"],
                     checks=len(checks))
    return result


def _history_path():
    return _cfg.data_home() / "health-history.json"


def read_history():
    path = _history_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save_history(history):
    path = _history_path()
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(history, indent=1))
    tmp.chmod(0o600)
    tmp.replace(path)
