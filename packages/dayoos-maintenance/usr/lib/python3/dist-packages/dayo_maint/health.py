"""System health checks for Dayo Maintenance (Phase 19).

Every check returns one of the Dayo maintenance statuses —
healthy / warning / critical / unknown / not_supported —
backed by measured evidence strings. There is deliberately
**no aggregate health score**: unlike risks (a full disk vs
a warm CPU) cannot be averaged into one honest number.
All external engines are imported lazily and every failure
degrades to ``unknown`` with the reason, never to a guess.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import config as _cfg

STATUSES = ("healthy", "warning", "critical", "unknown",
            "not_supported")


def _check(cid, label, status, detail, evidence="", recommendation=""):
    return {"id": cid, "label": label, "status": status,
            "detail": detail, "evidence": evidence,
            "recommendation": recommendation}


def _default_runner(argv, timeout=30):
    try:
        proc = subprocess.run(argv, capture_output=True, text=True,
                              timeout=timeout)
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _perf():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_perf import engine as perf  # noqa: PLC0415
    return perf


def _devices():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_devices import engine as dev  # noqa: PLC0415
    return dev


def _thresholds(config):
    return (config or _cfg.load_config()).get("thresholds", {}) or {}


def _perf_overview(runner=None):
    try:
        kwargs = {"runner": runner} if runner else {}
        return _perf().overview(**kwargs)
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ #
# Individual checks

def check_cpu(config=None, overview=None):
    th = _thresholds(config)
    ov = overview if overview is not None else _perf_overview()
    if ov is None:
        return _check("cpu", "CPU load", "unknown",
                      "Performance Center data unavailable")
    load = (ov.get("load") or {}).get("load1")
    cores = os.cpu_count() or 0
    if load is None or not cores:
        return _check("cpu", "CPU load", "unknown",
                      "load average unavailable")
    ratio = load / cores
    warn = th.get("load_warn_per_core", 1.5)
    status = "warning" if ratio > warn else "healthy"
    return _check(
        "cpu", "CPU load", status,
        f"1-min load {load:.2f} on {cores} cores "
        f"({ratio:.2f} per core)",
        evidence=f"load1={load} cores={cores}",
        recommendation=("Sustained load above ~1.5/core starves "
                        "interactive work — check Performance "
                        "Center → Startup/Processes."
                        if status == "warning" else ""))


def check_ram(config=None, overview=None):
    th = _thresholds(config)
    ov = overview if overview is not None else _perf_overview()
    mem = (ov or {}).get("memory") or {}
    total = mem.get("total_mb") or mem.get("MemTotal")
    avail = mem.get("available_mb") or mem.get("MemAvailable")
    if not total:
        return _check("ram", "Memory", "unknown",
                      "memory figures unavailable")
    used_pct = None
    if avail is not None:
        used_pct = round((total - avail) * 100 / total, 1)
    elif mem.get("used_percent") is not None:
        used_pct = mem["used_percent"]
    if used_pct is None:
        return _check("ram", "Memory", "unknown",
                      "used-memory figure unavailable",
                      evidence=json.dumps(mem)[:160])
    warn = th.get("ram_warn_percent", 90)
    crit = th.get("ram_critical_percent", 97)
    status = ("critical" if used_pct >= crit else
              "warning" if used_pct >= warn else "healthy")
    return _check(
        "ram", "Memory", status,
        f"{used_pct}% of {round(total / 1024, 1)} GB in use",
        evidence=f"used_percent={used_pct}",
        recommendation=("Close heavy applications or add RAM; "
                        "swap thrashing will follow."
                        if status != "healthy" else ""))


def filesystem_rows(mounts_path="/proc/mounts"):
    """Real per-filesystem usage via statvfs on /dev mounts."""
    mounts = []
    try:
        for line in Path(mounts_path).read_text(
                errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and (parts[0].startswith("/dev")
                                    or parts[0] == "overlay"):
                if parts[1] not in mounts:
                    mounts.append(parts[1])
    except OSError:
        pass
    if "/" not in mounts:
        mounts.append("/")
    rows = []
    for mount in mounts:
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        if total <= 0:
            continue
        used = total - free
        rows.append({
            "mountpoint": mount,
            "size_gb": round(total / 1e9, 1),
            "used_gb": round(used / 1e9, 1),
            "free_gb": round(free / 1e9, 1),
            "use_percent": round(used * 100 / total),
        })
    return rows


def check_storage(config=None, rows=None):
    th = _thresholds(config)
    rows = rows if rows is not None else filesystem_rows()
    if not rows:
        return _check("storage", "Storage utilization",
                      "unknown", "no filesystems reported")
    warn = th.get("disk_warn_percent", 85)
    crit = th.get("disk_critical_percent", 95)
    worst = max(rows, key=lambda r: r["use_percent"])
    status = ("critical" if worst["use_percent"] >= crit else
              "warning" if worst["use_percent"] >= warn
              else "healthy")
    detail = "; ".join(
        f"{r['mountpoint']} {r['use_percent']}% "
        f"({r['free_gb']} GB free)" for r in rows[:4])
    return _check(
        "storage", "Storage utilization", status, detail,
        evidence=f"worst={worst['mountpoint']} "
                 f"{worst['use_percent']}%",
        recommendation=("Free space on the fullest filesystem "
                        "(maintenance tasks can measure cache/"
                        "tmp reclaim safely)."
                        if status != "healthy" else ""))


def check_filesystem(mounts_path="/proc/mounts"):
    ro_dev = []
    try:
        lines = Path(mounts_path).read_text(
            errors="ignore").splitlines()
    except OSError:
        return _check("filesystem", "Filesystem state",
                      "unknown", "/proc/mounts unreadable")
    for line in lines:
        parts = line.split()
        if len(parts) >= 4 and parts[0].startswith("/dev"):
            opts = parts[3].split(",")
            if "ro" in opts:
                ro_dev.append(parts[1])
    if "/" in ro_dev:
        return _check(
            "filesystem", "Filesystem state", "critical",
            "root filesystem is mounted read-only",
            evidence=f"ro mounts: {', '.join(ro_dev)}",
            recommendation="Boot the recovery entry and run a "
                           "filesystem check from there; do "
                           "not write to this system.")
    if ro_dev:
        return _check(
            "filesystem", "Filesystem state", "warning",
            f"read-only mounts: {', '.join(ro_dev)}",
            evidence=f"ro mounts: {', '.join(ro_dev)}")
    return _check("filesystem", "Filesystem state", "healthy",
                  "all disk mounts read-write",
                  evidence=f"{len(lines)} mount lines parsed")


def check_disks():
    try:
        devices = _devices().storage_devices()
    except Exception as exc:  # noqa: BLE001
        return _check("disks", "Disk health (SMART)", "unknown",
                      f"Device Manager unavailable: {exc}")
    if not devices:
        return _check("disks", "Disk health (SMART)", "unknown",
                      "no storage devices reported")
    assessed = 0
    unhealthy = []
    for dev in devices:
        smart = dev.get("smart") or {}
        if smart.get("available"):
            assessed += 1
            verdict = str(smart.get("health")
                          or smart.get("result") or "").upper()
            if verdict and verdict not in ("PASSED", "PASS",
                                           "OK", "HEALTHY"):
                unhealthy.append(dev.get("name", "?"))
    if unhealthy:
        return _check(
            "disks", "Disk health (SMART)", "critical",
            f"SMART failing: {', '.join(unhealthy)}",
            recommendation="Back up immediately and replace "
                           "the failing drive.")
    if assessed:
        return _check("disks", "Disk health (SMART)", "healthy",
                      f"{assessed} device(s) SMART-passed")
    return _check(
        "disks", "Disk health (SMART)", "not_supported",
        "SMART data unavailable (install smartmontools for "
        "drive health detail)")


def check_gpu():
    try:
        gpus = _devices().gpus()
    except Exception as exc:  # noqa: BLE001
        return _check("gpu", "Graphics", "unknown",
                      f"Device Manager unavailable: {exc}")
    if not gpus:
        return _check("gpu", "Graphics", "unknown",
                      "no GPU reported by Device Manager")
    names = ", ".join(g.get("name") or "GPU" for g in gpus)
    return _check("gpu", "Graphics", "healthy",
                  f"{names}",
                  evidence="; ".join(
                      g.get("renderer", "") for g in gpus))


def check_temperatures(config=None, overview=None):
    th = _thresholds(config)
    ov = overview if overview is not None else _perf_overview()
    temps = (ov or {}).get("temperatures") or {}
    values = [v for v in temps.values()
              if isinstance(v, (int, float))]
    if not values:
        return _check("temperatures", "Temperatures",
                      "not_supported",
                      "no temperature sensors reported")
    hottest = max(values)
    warn = th.get("temp_warn_c", 85)
    crit = th.get("temp_critical_c", 100)
    status = ("critical" if hottest >= crit else
              "warning" if hottest >= warn else "healthy")
    return _check(
        "temperatures", "Temperatures", status,
        f"hottest sensor {hottest}°C",
        evidence=f"sensors={len(values)} max={hottest}",
        recommendation=("Check cooling/airflow; sustained "
                        "high temps throttle performance."
                        if status != "healthy" else ""))


def check_battery(config=None, overview=None):
    ov = overview if overview is not None else _perf_overview()
    battery = (ov or {}).get("battery") or {}
    percent = battery.get("percent")
    if percent is None:
        return _check("battery", "Battery", "not_supported",
                      "no battery reported (desktop/VM?)")
    health = battery.get("health_percent")
    status = "healthy"
    notes = [f"{percent}%"]
    if health is not None:
        notes.append(f"health {health}%")
        if health < 70:
            status = "warning"
    if battery.get("on_ac") is False and percent < \
            _thresholds(config).get("battery_warn_percent", 20):
        status = "warning"
    return _check("battery", "Battery", status,
                  ", ".join(notes),
                  evidence=json.dumps(battery)[:160])


def check_network():
    try:
        ifaces = _devices().network_interfaces()
    except Exception as exc:  # noqa: BLE001
        return _check("network", "Network", "unknown",
                      f"Device Manager unavailable: {exc}")
    real = [i for i in ifaces
            if i.get("name") not in ("lo",)]
    if not real:
        return _check("network", "Network", "warning",
                      "no non-loopback interfaces")
    up = [i for i in real
          if (i.get("operstate") or i.get("state")) == "up"]
    if up:
        return _check("network", "Network", "healthy",
                      f"{len(up)} interface(s) up: "
                      + ", ".join(i["name"] for i in up))
    return _check("network", "Network", "warning",
                  "interfaces present but none up",
                  recommendation="Check cable/Wi-Fi in "
                                 "Settings → Connections.")


def parse_failed_services(text):
    names = []
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] == "●":
            names.append(parts[1])
        elif parts and parts[0].endswith(".service"):
            names.append(parts[0])
    return names


def check_services(runner=None):
    if not shutil.which("systemctl"):
        return _check("services", "Failed services",
                      "not_supported",
                      "systemctl not available")
    run = runner or _default_runner
    rc, out, _err = run(["systemctl", "--failed", "--no-legend",
                         "--no-pager"])
    if rc != 0:
        return _check("services", "Failed services", "unknown",
                      "systemctl unreachable (no systemd bus?)")
    failed = parse_failed_services(out)
    if failed:
        return _check(
            "services", "Failed services", "warning",
            f"{len(failed)} failed unit(s): "
            + ", ".join(failed[:5]),
            evidence=", ".join(failed),
            recommendation="Inspect with `systemctl status "
                           "<unit>` or Diagnostics.")
    return _check("services", "Failed services", "healthy",
                  "no failed systemd units")


def parse_boot_errors(text):
    count = 0
    for line in (text or "").splitlines():
        if "error" in line.lower() or "failed" in line.lower():
            count += 1
    return count


def check_boot(runner=None):
    if not shutil.which("journalctl"):
        return _check("boot", "Boot errors", "not_supported",
                      "journalctl not available")
    run = runner or _default_runner
    rc, out, _err = run(["journalctl", "-b", "-p", "err",
                         "--no-pager", "-n", "200"])
    if rc != 0:
        return _check("boot", "Boot errors", "unknown",
                      "journal unreachable")
    errors = parse_boot_errors(out)
    if errors:
        return _check("boot", "Boot errors", "warning",
                      f"{errors} error-severity journal lines "
                      f"this boot (sampled)",
                      recommendation="Open Diagnostics → Boot "
                                     "logs for detail.")
    return _check("boot", "Boot errors", "healthy",
                  "no error-severity lines sampled this boot")


def check_packages(runner=None):
    if not shutil.which("dpkg"):
        return _check("packages", "Package manager",
                      "not_supported", "dpkg not available")
    run = runner or _default_runner
    rc, out, err = run(["dpkg", "--audit"])
    problems = [l for l in (out or "").splitlines() if l.strip()]
    if rc != 0:
        return _check("packages", "Package manager", "unknown",
                      f"dpkg --audit failed: {err.strip()[:120]}")
    if problems:
        return _check(
            "packages", "Package manager", "critical",
            f"{len(problems)} package(s) need attention "
            f"(dpkg --audit)",
            evidence="; ".join(problems)[:300],
            recommendation="Recovery can run `dayo-updates "
                           "repair` (dpkg --configure -a + "
                           "apt-get -f install) after "
                           "confirmation.")
    return _check("packages", "Package manager", "healthy",
                  "dpkg database consistent (audit clean)")


def check_updates():
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_updates import engine as upd  # noqa: PLC0415
        overview = upd.overview()
    except Exception as exc:  # noqa: BLE001
        return _check("updates", "Updates", "unknown",
                      f"Update Center unavailable: {exc}")
    last = overview.get("last_check")
    if not last:
        return _check("updates", "Updates", "unknown",
                      "no update check recorded yet",
                      recommendation="Run an update check in "
                                     "Update Center.")
    security = last.get("security") or 0
    if security:
        return _check(
            "updates", "Updates", "warning",
            f"{security} security update(s) pending at last "
            f"check ({last.get('at')})",
            evidence=f"security_count={security}",
            recommendation="Open Update Center to install "
                           "security updates.")
    return _check("updates", "Updates", "healthy",
                  f"no security updates pending at last check "
                  f"({last.get('at')})")


def backup_destinations(config=None):
    """Phase 6 destinations from maintenance config + its own
    profile configs (user ~/.config/dayoos/backup.json and
    system /etc/dayoos/backup.json), parsed defensively."""
    cfg = config or _cfg.load_config()
    dests = list(cfg.get("backup_destinations") or [])
    for candidate in (Path.home() / ".config" / "dayoos"
                      / "backup.json",
                      Path("/etc/dayoos/backup.json")):
        try:
            data = json.loads(candidate.read_text())
        except Exception:  # noqa: BLE001
            continue
        for profile in data.get("profiles", []) or []:
            dest = profile.get("dest") or profile.get("destination")
            if dest and dest not in dests:
                dests.append(dest)
    return dests


def _backup_engine():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_backup import engine as backup  # noqa: PLC0415
    return backup


def check_backup(config=None, dests=None):
    th = _thresholds(config)
    dests = dests if dests is not None else backup_destinations(config)
    if not dests:
        return _check(
            "backup", "Backup status", "unknown",
            "no backup destinations configured (add in Backup "
            "Manager or Maintenance settings)",
            recommendation="A system without backups cannot "
                           "be rolled back safely.")
    try:
        backup = _backup_engine()
    except Exception as exc:  # noqa: BLE001
        return _check("backup", "Backup status", "unknown",
                      f"Backup engine unavailable: {exc}")
    max_age_days = th.get("backup_max_age_days", 14)
    notes = []
    worst_status = "healthy"
    for dest in dests:
        path = Path(dest)
        if not path.is_dir():
            notes.append(f"{dest}: missing")
            worst_status = "warning"
            continue
        backups = backup.list_backups(path)
        if not backups:
            notes.append(f"{dest}: no completed backups")
            worst_status = "warning"
            continue
        newest = backups[0]
        notes.append(f"{dest}: last {newest.get('created_at', '?')}"
                     f" ({len(backups)} total)")
        try:
            created = time.strptime(
                str(newest.get("created_at"))[:19],
                "%Y-%m-%dT%H:%M:%S")
            age_days = (time.time()
                        - time.mktime(created)) / 86400
            if age_days > max_age_days and worst_status == "healthy":
                worst_status = "warning"
        except (ValueError, OverflowError):
            pass
    return _check("backup", "Backup status", worst_status,
                  "; ".join(notes),
                  recommendation=("Run/verify a backup soon; "
                                  "overdue backups leave no "
                                  "rollback point."
                                  if worst_status != "healthy"
                                  else ""))


def check_security():
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_security import engine as sec  # noqa: PLC0415
        status = sec.firewall_status()
    except Exception as exc:  # noqa: BLE001
        return _check("security", "Firewall", "unknown",
                      f"Security Center unavailable: {exc}")
    state = str(status.get("state") or "").lower()
    detail = status.get("detail") or state or "reported"
    if state in ("active", "enabled", "enforcing"):
        return _check("security", "Firewall", "healthy", detail)
    if state in ("disabled", "inactive", "off"):
        return _check(
            "security", "Firewall", "warning",
            f"firewall reported {state or 'inactive'}",
            recommendation="Review in Dayo Security Center — "
                           "Dayo OS defaults to inbound-deny.")
    return _check("security", "Firewall", "unknown", detail)


CHECKS = (
    ("cpu", check_cpu), ("ram", check_ram),
    ("storage", check_storage), ("filesystem", check_filesystem),
    ("disks", check_disks), ("gpu", check_gpu),
    ("temperatures", check_temperatures),
    ("battery", check_battery), ("network", check_network),
    ("services", check_services), ("boot", check_boot),
    ("packages", check_packages), ("updates", check_updates),
    ("backup", check_backup), ("security", check_security),
)


def run_checks(config=None, runner=None, overview=None):
    """Run every health check; failures degrade, never raise."""
    results = []
    ov = overview
    perf_needed = {"cpu", "ram", "temperatures", "battery"}
    for cid, fn in CHECKS:
        try:
            if cid in perf_needed:
                if ov is None:
                    ov = _perf_overview(runner)
                result = fn(config=config, overview=ov)
            elif cid in ("services", "boot", "packages"):
                result = fn(runner=runner)
            elif cid == "backup":
                result = fn(config=config)
            elif cid == "storage":
                result = fn(config=config)
            else:
                result = fn()
        except Exception as exc:  # noqa: BLE001
            result = _check(cid, cid, "unknown",
                            f"check failed: {exc}")
        results.append(result)
    return results


def summarize(results):
    counts = {status: 0 for status in STATUSES}
    for result in results:
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    attention = [r for r in results
                 if r["status"] in ("critical", "warning")]
    return {"counts": counts, "attention": attention,
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                         time.gmtime())}


# ------------------------------------------------------------------ #
# History (append-only JSONL in the data home)

def _history_path():
    return _cfg.data_home() / "health-history.jsonl"


def record(results):
    path = _history_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                 time.gmtime()),
             "checks": {r["id"]: r["status"] for r in results}}
    with path.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")


def history(limit=30):
    path = _history_path()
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
