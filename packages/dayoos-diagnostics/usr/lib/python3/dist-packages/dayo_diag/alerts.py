"""Configurable alerts (Phase 27 §16).

Evaluates current conditions (health checks, sensors,
storage, failed services, crashes, battery, network)
into alert intents. Dedup: same key within the config
window is suppressed. Delivery delegates to
Maintenance's notify() when importable; otherwise the
intent is recorded in the audit log only (honest
"would notify"). No daemon: evaluation happens when
the Diagnostics Center runs or on `alerts-check`.
Do-Not-Disturb is expressed by disabling categories in
config (and Maintenance notify honours its own state).
"""

import json
import time
from pathlib import Path

from . import audit, config as _cfg, crash, health

CATEGORY_KEYS = {
    "critical_errors": "Critical system errors",
    "low_storage": "Storage running low",
    "overheating": "Overheating",
    "failed_services": "Failed services",
    "disk_health": "Disk health warnings",
    "battery": "Battery issues",
    "network_disconnect": "Network disconnections",
    "memory_pressure": "Memory pressure",
    "app_crashes": "Application crashes",
}


def _sent_path():
    return _cfg.data_home() / "alerts-sent.json"


def _load_sent():
    path = _sent_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_sent(sent):
    path = _sent_path()
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(sent))
    tmp.chmod(0o600)
    tmp.replace(path)


def evaluate(state=None, runner=None, health_result=None,
             send=True):
    """Return alert intents; optionally deliver new ones."""
    state = state or _cfg.load_state()
    toggles = state.get("alerts") or {}
    result = health_result or health.run_health_check(
        state=state, runner=runner, save=False)
    by_id = {c["id"]: c for c in result.get("checks", [])}
    intents = []

    def add(category, key, severity, title, body):
        if not toggles.get(category, True):
            return
        intents.append({
            "key": key, "category": category,
            "severity": severity, "title": title,
            "body": body})

    for check in result.get("checks", []):
        if check["status"] == "critical":
            add("critical_errors",
                f"critical:{check['id']}", "critical",
                f"{check['label']}: critical",
                check.get("detail", ""))
        elif check["status"] == "warning":
            category = None
            cid = check["id"]
            if cid == "storage" or cid == "filesystem":
                category = "low_storage"
            elif cid == "temperatures":
                category = "overheating"
            elif cid == "services":
                category = "failed_services"
            elif cid == "disks":
                category = "disk_health"
            elif cid == "battery":
                category = "battery"
            elif cid == "network":
                category = "network_disconnect"
            elif cid in ("ram", "memory_pressure"):
                category = "memory_pressure"
            if category:
                add(category, f"warn:{cid}", "warning",
                    f"{check['label']}: warning",
                    check.get("detail", ""))

    # crash recency (native category)
    crashes = crash.analyze(runner=runner)
    if crashes.get("count"):
        add("app_crashes", "crashes:recent", "warning",
            f"{crashes['count']} crash entr(ies) "
            f"recorded",
            "See Diagnostics → Crashes analysis")

    window = int(state.get(
        "alert_dedup_window_seconds") or 1800)
    now = time.time()
    sent = _load_sent()
    fresh, suppressed = [], []
    for intent in intents:
        last = sent.get(intent["key"], 0)
        if now - last < window:
            suppressed.append(intent)
        else:
            fresh.append(intent)

    delivered = []
    if send and state.get("alerts_enabled", True):
        delivered = _deliver(fresh)
        for intent in fresh:
            sent[intent["key"]] = now
        if fresh:
            _save_sent(sent)
    elif send:
        delivered = []
    audit.record("alerts.evaluate",
                 f"{len(fresh)} new, "
                 f"{len(suppressed)} suppressed")
    return {"intents": intents, "fresh": fresh,
            "suppressed": suppressed,
            "delivered": delivered,
            "alerts_enabled": bool(
                state.get("alerts_enabled", True)),
            "health_overall": result.get("overall")}


def _deliver(intents):
    delivered = []
    notify_fn = None
    try:
        from dayo_maint.notify import notify
        notify_fn = notify
    except Exception:  # noqa: BLE001
        here = Path(__file__).resolve()
        cand = here.parents[6] / "dayoos-maintenance" \
            / "usr" / "lib" / "python3" \
            / "dist-packages"
        if (cand / "dayo_maint").is_dir():
            import sys
            sys.path.insert(0, str(cand))
            try:
                from dayo_maint.notify import notify
                notify_fn = notify
            except Exception:  # noqa: BLE001
                notify_fn = None
    for intent in intents:
        record = {**intent}
        if notify_fn is not None:
            try:
                notify_fn(
                    f"diag:{intent['key']}",
                    "diagnostics", intent["title"],
                    intent["body"],
                    urgency=("critical"
                             if intent["severity"]
                             == "critical"
                             else "normal"))
                record["via"] = "maintenance-notify"
            except Exception as exc:  # noqa: BLE001
                record["via"] = f"notify failed: {exc}"
        else:
            record["via"] = "audit-only (maintenance " \
                            "notify unavailable)"
        audit.record("alert.notify", intent["key"],
                     severity=intent["severity"])
        delivered.append(record)
    return delivered
