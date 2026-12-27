"""Matter & Thread — EXPERIMENTAL detection only (Phase 22, §6).

Dayo ships no Matter controller and claims no Matter or
Thread compatibility. This module only *detects*:

- a locally running python-matter-server / chip-tool
  (presence of binaries/modules),
- Thread-like network interfaces (wpan*/thread*) from
  /sys/class/net,
- mDNS `_matter._tcp` records a caller already discovered.

Commissioning and device control are NOT IMPLEMENTED.
Everything here is labelled experimental and NOT TESTED
with real hardware (none exists in the build sandbox).
"""

import glob
import shutil
from pathlib import Path

EXPERIMENTAL_DETAIL = (
    "EXPERIMENTAL: detection only. Dayo OS has no Matter "
    "controller, performs no commissioning, and has not "
    "been tested with any Matter/Thread device. Use a "
    "dedicated controller (e.g. Home Assistant with a "
    "Thread border router) for real Matter devices; this "
    "panel will then only *report* what such a controller "
    "presence looks like.")


def _module_present(name):
    try:
        __import__(name)
        return True
    except Exception:  # noqa: BLE001
        return False


def status(discovered=None, net_root=None, config=None):
    from . import config as _cfg
    cfg = config or _cfg.load_config()
    enabled = _cfg.privacy_enabled(cfg, "matter_experimental")
    tools = {
        "matter-server": shutil.which("matter-server")
        is not None,
        "chip-tool": shutil.which("chip-tool") is not None,
        "python-matter-server module": _module_present(
            "matter_server"),
    }
    net_base = Path(net_root) if net_root else \
        Path("/sys/class/net")
    thread_ifaces = []
    if net_base.is_dir():
        for entry in sorted(net_base.iterdir()):
            if entry.name.startswith(("wpan", "thread")):
                thread_ifaces.append(entry.name)
    matter_records = [r for r in (discovered or [])
                      if str(r.get("service_type", ""))
                      .startswith("_matter")]
    return {
        "experimental": True,
        "enabled": enabled,
        "tools": tools,
        "thread_interfaces": thread_ifaces,
        "matter_mdns_seen": len(matter_records),
        "matter_records": matter_records,
        "commissioning": "NOT IMPLEMENTED",
        "controls": "NOT IMPLEMENTED",
        "glob_fallback_interfaces": sorted(
            glob.glob("/sys/class/net/wpan*")),
        "detail": EXPERIMENTAL_DETAIL,
    }
