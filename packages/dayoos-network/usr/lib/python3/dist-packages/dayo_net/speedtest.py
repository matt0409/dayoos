"""Opt-in speed test (§12) — explicit server, no background.

Dayo hardcodes no test provider. The user supplies (or
pre-configures) a download URL; the test streams it with
a byte cap + hard timeout, measures latency/jitter with
ping, and reports the exact server used. Upload is only
measured against endpoints that accept it — by default
Dayo reports download+latency and labels upload not
measured rather than faking a number. Nothing runs
without an explicit call.
"""

import time
import urllib.error
import urllib.request

from . import audit, diagnostics as _diag


class SpeedTestError(Exception):
    pass


def _validate_url(url):
    text = str(url or "").strip()
    if not (text.startswith("http://")
            or text.startswith("https://")):
        raise SpeedTestError(
            "test URL must be http(s)://… — choose a "
            "test server you trust and display it to "
            "the user before running")
    return text


def measure_download(url, max_bytes=25_000_000,
                     timeout_s=30, chunk=262144,
                     opener=None):
    """Stream `url` up to max_bytes; return throughput."""
    text = _validate_url(url)
    open_fn = opener or urllib.request.urlopen
    req = urllib.request.Request(
        text, headers={"User-Agent": "DayoNetworkCenter"})
    started = time.monotonic()
    received = 0
    status = None
    try:
        with open_fn(req, timeout=timeout_s) as resp:
            status = getattr(resp, "status", None)
            while received < max_bytes:
                block = resp.read(
                    min(chunk, max_bytes - received))
                if not block:
                    break
                received += len(block)
                if time.monotonic() - started > timeout_s:
                    break
    except (urllib.error.URLError, OSError,
            ValueError) as exc:
        return {"ok": False, "url": text,
                "detail": f"download failed: {exc}",
                "bytes": received,
                "elapsed_s": round(
                    time.monotonic() - started, 3)}
    elapsed = max(time.monotonic() - started, 0.001)
    mbps = received * 8 / elapsed / 1_000_000
    return {"ok": received > 0, "url": text,
            "status": status, "bytes": received,
            "elapsed_s": round(elapsed, 3),
            "download_mbps": round(mbps, 2),
            "detail": None if received else
            "server returned no data"}


def latency(target="127.0.0.1", runner=None):
    result = _diag.ping(target, count=5, runner=runner)
    rtt = result.get("rtt") or {}
    return {"target": target,
            "ok": result.get("ok", False),
            "avg_ms": rtt.get("avg_ms"),
            "min_ms": rtt.get("min_ms"),
            "max_ms": rtt.get("max_ms"),
            "packet_loss_percent":
                result.get("loss_percent")}


def run_test(url=None, latency_target="127.0.0.1",
             confirm=False, runner=None, opener=None,
             max_bytes=25_000_000, timeout_s=30):
    if not confirm:
        raise SpeedTestError(
            "speed tests contact an external server and "
            "consume bandwidth; explicit confirmation "
            "required")
    if not url:
        raise SpeedTestError(
            "no test server configured; supply a "
            "download URL (Dayo hardcodes no provider)")
    _validate_url(url)
    audit.history("speedtest.run", str(url)[:200])
    download = measure_download(
        url, max_bytes=max_bytes, timeout_s=timeout_s,
        opener=opener)
    lat = latency(latency_target, runner=runner)
    return {
        "server": url,
        "download": download,
        "latency": lat,
        "upload": {"measured": False,
                   "detail": "upload not measured: no "
                             "trusted echo endpoint is "
                             "configured (Dayo does not "
                             "invent upload numbers)"},
        "notice": "single-stream measurement to the "
                  "server above; results vary with "
                  "server load, Wi-Fi conditions and "
                  "time of day — not a guaranteed ISP "
                  "speed",
    }
