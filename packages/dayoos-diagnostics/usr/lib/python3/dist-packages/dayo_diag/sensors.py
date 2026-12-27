"""Temperature/fan/voltage sensors (Phase 27 §9).

Sources, in order: lm-sensors' sysfs exposure
(/sys/class/hwmon/* with temp*_input, fan*_input,
in*_input in milli-units), thermal zones
(/sys/class/thermal/thermal_zone*), and NVMe hwmon
entries under hwmon. Every reading carries its source
path. Thresholds come from config or the sensor's own
`*_crit` files — no universal temperature assumptions.
Absence everywhere = unknown, never invented readings.
"""

from pathlib import Path

SYS = "/sys"


def _read(path, default=""):
    try:
        return Path(path).read_text(errors="replace").strip()
    except OSError:
        return default


def _read_int(path, default=None):
    try:
        return int(_read(path))
    except ValueError:
        return default


def _scaled(path, divisor, default=None):
    value = _read_int(path, default)
    return round(value / divisor, 1) if value is not None \
        else default


def hwmon_sensors(sys_root=SYS):
    base = Path(sys_root) / "class/hwmon"
    devices = []
    if not base.is_dir():
        return {"available": False, "devices": [],
                "detail": "hwmon sysfs absent (lm-sensors "
                          "drivers not loaded)"}
    for entry in sorted(base.iterdir(), key=lambda p: p.name):
        name = _read(entry / "name") or entry.name
        chipset = _read(entry / "device/name") or None
        sensors = {"temperatures": [], "fans": [],
                   "voltages": []}
        for channel in range(1, 17):
            label = _read(entry / f"temp{channel}_label")
            raw = _read_int(entry / f"temp{channel}_input")
            if raw is not None:
                sensors["temperatures"].append({
                    "channel": channel,
                    "label": label or f"temp{channel}",
                    "celsius": round(raw / 1000, 1),
                    "crit_celsius": _scaled(
                        entry / f"temp{channel}_crit",
                        1000),
                    "source": str(
                        entry / f"temp{channel}_input"),
                })
            fan = _read_int(entry / f"fan{channel}_input")
            if fan is not None:
                sensors["fans"].append({
                    "channel": channel,
                    "label": _read(entry
                                   / f"fan{channel}_label")
                    or f"fan{channel}",
                    "rpm": fan,
                    "source": str(entry
                                  / f"fan{channel}_input"),
                })
        for channel in range(0, 16):
            volts = _read_int(entry / f"in{channel}_input")
            if volts is not None:
                sensors["voltages"].append({
                    "channel": channel,
                    "label": _read(entry
                                   / f"in{channel}_label")
                    or f"in{channel}",
                    "volts": round(volts / 1000, 3),
                    "source": str(entry
                                  / f"in{channel}_input"),
                })
        devices.append({
            "name": name, "chipset": chipset,
            "path": str(entry), **sensors,
            "has_readings": any(sensors.values())})
    return {"available": any(d["has_readings"]
                             for d in devices),
            "devices": devices,
            "detail": None
            if any(d["has_readings"] for d in devices)
            else "hwmon present but no readable channels"}


def thermal_zones(sys_root=SYS):
    base = Path(sys_root) / "class/thermal"
    zones = []
    if not base.is_dir():
        return {"available": False, "zones": [],
                "detail": "thermal sysfs absent"}
    for entry in sorted(base.glob("thermal_zone*")):
        milli = _read_int(entry / "temp")
        if milli is None:
            continue
        zones.append({
            "name": entry.name,
            "type": _read(entry / "type") or None,
            "celsius": round(milli / 1000, 1),
            "trip_points_c": [
                round(v / 1000, 1) for v in
                (_read_int(entry / f"trip_point_{i}_temp")
                 for i in range(6))
                if v is not None],
            "source": str(entry / "temp"),
        })
    return {"available": bool(zones), "zones": zones,
            "detail": None if zones else
            "no readable thermal zones"}


def nvme_temperatures(sys_root=SYS):
    """NVMe temps via hwmon entries named nvme*."""
    hwmon = hwmon_sensors(sys_root)
    out = []
    for dev in hwmon.get("devices", []):
        if "nvme" in (dev.get("name") or "").lower() \
                or "nvme" in (dev.get("chipset")
                              or "").lower():
            for temp in dev["temperatures"]:
                out.append({"device": dev["name"],
                            "label": temp["label"],
                            "celsius": temp["celsius"],
                            "source": temp["source"]})
    return {"available": bool(out), "readings": out,
            "detail": None if out else
            "no NVMe hwmon temperature exposed"}


def all_sensors(sys_root=SYS):
    hwmon = hwmon_sensors(sys_root)
    thermal = thermal_zones(sys_root)
    nvme = nvme_temperatures(sys_root)
    return {
        "hwmon": hwmon, "thermal_zones": thermal,
        "nvme": nvme,
        "any_available": bool(hwmon["available"]
                              or thermal["available"]
                              or nvme["available"]),
        "detail": None if (hwmon["available"]
                           or thermal["available"])
        else "no sensor readings exposed by this "
             "hardware/kernel (common in VMs)"}


def hottest_readings(sensors):
    """Flat [{'source','label','celsius','crit_celsius'}]
    across hwmon + thermal zones for threshold checks."""
    out = []
    for dev in (sensors.get("hwmon") or {}).get(
            "devices", []):
        for temp in dev.get("temperatures", []):
            out.append({
                "source": f"hwmon:{dev['name']}",
                "label": temp["label"],
                "celsius": temp["celsius"],
                "crit_celsius": temp.get("crit_celsius")})
    for zone in (sensors.get("thermal_zones")
                 or {}).get("zones", []):
        crits = zone.get("trip_points_c") or []
        out.append({
            "source": f"thermal:{zone['type'] or zone['name']}",
            "label": zone["type"] or zone["name"],
            "celsius": zone["celsius"],
            "crit_celsius": max(crits) if crits else None})
    return out
