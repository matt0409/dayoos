"""Network usage monitoring (§10) from kernel counters.

Rates come from /proc/net/dev deltas (same math as
Performance Center's net_rates, implemented locally to
keep this package independent). Sampling is caller-
driven: the engine sleeps the user-chosen interval
between two counter reads; nothing polls in background,
nothing starts at boot. Wrap/reset handling: negative
deltas (counter reset/interface bounce) clamp to 0 and
are flagged.
"""

import time
from pathlib import Path

from . import sysinfo

PROC_UPTIME = Path("/proc/uptime")


def system_uptime_s(proc_uptime=None):
    path = Path(proc_uptime) if proc_uptime else PROC_UPTIME
    try:
        return float(path.read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def rates(prev, curr, dt):
    if dt <= 0:
        return {}
    out = {}
    for name, cur in curr.items():
        old = prev.get(name)
        if not old:
            continue
        rx_delta = cur["rx_bytes"] - old["rx_bytes"]
        tx_delta = cur["tx_bytes"] - old["tx_bytes"]
        wrapped = rx_delta < 0 or tx_delta < 0
        out[name] = {
            "rx_bps": max(rx_delta, 0) / dt,
            "tx_bps": max(tx_delta, 0) / dt,
            "rx_bytes_total": cur["rx_bytes"],
            "tx_bytes_total": cur["tx_bytes"],
            "rx_packets": cur["rx_packets"],
            "tx_packets": cur["tx_packets"],
            "rx_errors": cur["rx_errors"],
            "tx_errors": cur["tx_errors"],
            "rx_dropped": cur["rx_dropped"],
            "tx_dropped": cur["tx_dropped"],
            "counter_wrapped": wrapped,
        }
    return out


def human_bytes(value):
    size = float(value or 0)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" \
                else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TiB"


def human_rate(bps):
    return f"{human_bytes(bps)}/s"


def snapshot(interval_s=2, runner=None, sleep_fn=None,
             proc_dev=None):
    """Two counter reads `interval_s` apart (live)."""
    interval = max(float(interval_s or 2), 0.1)
    sleep = sleep_fn or time.sleep
    before = sysinfo.counters(proc_dev)
    started = time.monotonic()
    sleep(interval)
    after = sysinfo.counters(proc_dev)
    dt = time.monotonic() - started
    live = rates(before, after, dt)
    ifaces = {i["name"]: i for i in
              sysinfo.interfaces(proc_dev=proc_dev,
                                 runner=runner)}
    for name, rate in live.items():
        info = ifaces.get(name, {})
        rate["kind"] = info.get("kind")
        rate["operstate"] = info.get("operstate")
        rate["speed_mbps"] = info.get("speed_mbps")
    totals = {
        "rx_bps": sum(r["rx_bps"] for r in live.values()),
        "tx_bps": sum(r["tx_bps"] for r in live.values()),
        "rx_bytes_total": sum(
            r["rx_bytes_total"] for r in live.values()),
        "tx_bytes_total": sum(
            r["tx_bytes_total"] for r in live.values()),
    }
    return {
        "interval_s": dt,
        "interfaces": live,
        "totals": totals,
        "totals_human": {
            "download": human_rate(totals["rx_bps"]),
            "upload": human_rate(totals["tx_bps"]),
            "received_total": human_bytes(
                totals["rx_bytes_total"]),
            "sent_total": human_bytes(
                totals["tx_bytes_total"]),
        },
        "system_uptime_s": system_uptime_s(),
        "detail": "sampled live from /proc/net/dev over "
                  "one interval; no background polling",
    }
