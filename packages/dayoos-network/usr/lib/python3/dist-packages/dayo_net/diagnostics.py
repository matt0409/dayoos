"""Network diagnostics toolkit (§11).

Every tool is built as a validated argv list and run
through proc.run (no shell, always timed out). Parsers
are pure. Targets are validated as hostnames/IPs before
they can reach argv. Tools missing from the target
system report unavailable instead of failing obscurely.
"""

import re
import socket
import time
import urllib.error
import urllib.request

from . import audit, dns as _dns, nmcli as _nm, proc as _proc, sysinfo

HOST_RE = re.compile(
    r"^[A-Za-z0-9]([A-Za-z0-9\-\.]*[A-Za-z0-9])?$")


class DiagError(Exception):
    pass


def validate_target(target):
    text = str(target or "").strip()
    if not text or len(text) > 253:
        raise DiagError(f"invalid target {target!r}")
    try:
        import ipaddress
        ipaddress.ip_address(text)
        return text
    except ValueError:
        pass
    if not HOST_RE.match(text) or ".." in text:
        raise DiagError(
            f"invalid target {target!r} (hostname or IP "
            f"expected; no spaces/shell characters)")
    return text


# ------------------------------------------------------------------ #
# ping

def parse_ping(text):
    loss = None
    m = re.search(r"(\d+(?:\.\d+)?)% packet loss", text or "")
    if m:
        loss = float(m.group(1))
    avg = None
    m = re.search(
        r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/"
        r"([\d.]+)/([\d.]+)", text or "")
    if m:
        avg = {"min_ms": float(m.group(1)),
               "avg_ms": float(m.group(2)),
               "max_ms": float(m.group(3)),
               "mdev_ms": float(m.group(4))}
    transmitted = received = None
    m = re.search(r"(\d+) packets transmitted, "
                  r"(\d+) received", text or "")
    if m:
        transmitted, received = int(m.group(1)), int(m.group(2))
    return {"loss_percent": loss, "rtt": avg,
            "transmitted": transmitted,
            "received": received}


def ping(target, count=3, timeout_s=5, runner=None):
    host = validate_target(target)
    count = max(1, min(int(count or 3), 20))
    tool = _proc.which("ping")
    if not tool and runner is None:
        return {"tool": "ping", "available": False,
                "detail": "iputils-ping not present; "
                          "install via App Center"}
    argv = [tool or "ping", "-c", str(count),
            "-W", str(max(1, int(timeout_s))), host]
    started = time.monotonic()
    try:
        rc, out, err = _proc.run(argv, timeout=timeout_s
                                 + count + 5, runner=runner)
    except _proc.ProcError as exc:
        return {"tool": "ping", "available": True,
                "ok": False, "detail": str(exc)}
    parsed = parse_ping(out)
    audit.history("diag.ping", host)
    return {"tool": "ping", "available": True,
            "ok": rc == 0 and parsed["received"] not in
            (None, 0),
            "target": host, "elapsed_s":
            round(time.monotonic() - started, 3),
            **parsed,
            "raw_tail": out.strip().splitlines()[-3:]
            if out.strip() else
            [(err or "").strip()[:200]]}


def traceroute(target, runner=None):
    host = validate_target(target)
    tool = _proc.which("traceroute")
    if not tool and runner is None:
        # tracepath fallback (iputils) when present
        tool = _proc.which("tracepath")
        if not tool:
            return {"tool": "traceroute",
                    "available": False,
                    "detail": "traceroute/tracepath not "
                              "present; install via App "
                              "Center"}
        argv = [tool, "-n", "-m", "20", host]
        name = "tracepath"
    else:
        argv = [tool or "traceroute", "-n", "-m", "20",
                "-w", "3", host]
        name = "traceroute"
    try:
        rc, out, err = _proc.run(argv, timeout=90,
                                 runner=runner)
    except _proc.ProcError as exc:
        return {"tool": name, "available": True,
                "ok": False, "detail": str(exc)}
    hops = [ln.strip() for ln in out.splitlines()
            if ln.strip() and ln.strip()[0].isdigit()]
    audit.history("diag.traceroute", host)
    return {"tool": name, "available": True,
            "ok": rc == 0, "target": host, "hops": hops,
            "detail": None if rc == 0 else
            (err or out).strip()[:300]}


def dns_lookup(hostname, runner=None):
    result = _dns.lookup(hostname)
    audit.history("diag.dns", str(hostname)[:100])
    return {"tool": "dns", **result}


def ip_config(runner=None):
    return {"tool": "ip", "available": True,
            "interfaces": sysinfo.interfaces(runner=runner),
            "routes": sysinfo.routes(runner=runner)}


def route_inspection(runner=None):
    routes = sysinfo.routes(runner=runner)
    return {"tool": "route", "available": True,
            "routes": routes,
            "default": sysinfo.default_gateway(routes)}


def tcp_connect(host, port, timeout_s=5):
    host = validate_target(host)
    try:
        port = int(port)
    except (TypeError, ValueError) as exc:
        raise DiagError("port must be a number") from exc
    if not (1 <= port <= 65535):
        raise DiagError("port must be 1-65535")
    started = time.monotonic()
    try:
        with socket.create_connection(
                (host, port), timeout=timeout_s) as sock:
            peer = sock.getpeername()
        ok, detail = True, f"connected to {peer}"
    except OSError as exc:
        ok, detail = False, str(exc)
    audit.history("diag.tcp", f"{host}:{port}")
    return {"tool": "tcp", "ok": ok, "target": host,
            "port": port, "detail": detail,
            "elapsed_s": round(
                time.monotonic() - started, 3)}


def http_check(url, timeout_s=10):
    text = str(url or "").strip()
    if not (text.startswith("http://")
            or text.startswith("https://")):
        raise DiagError(
            "URL must start with http:// or https://")
    started = time.monotonic()
    try:
        req = urllib.request.Request(
            text, method="HEAD",
            headers={"User-Agent": "DayoNetworkCenter"})
        with urllib.request.urlopen(
                req, timeout=timeout_s) as resp:
            status = resp.status
            final = resp.geturl()
    except urllib.error.HTTPError as exc:
        status, final = exc.code, text
    except (urllib.error.URLError, OSError,
            ValueError) as exc:
        return {"tool": "http", "ok": False, "url": text,
                "detail": f"request failed: {exc}",
                "elapsed_s": round(
                    time.monotonic() - started, 3)}
    audit.history("diag.http", text[:200])
    return {"tool": "http", "ok": 200 <= status < 400,
            "url": text, "final_url": final,
            "status": status,
            "elapsed_s": round(
                time.monotonic() - started, 3)}


def mtu_probe(target, runner=None):
    """DF ping at increasing sizes; needs CAP_NET_RAW
    via ping_group_range on most systems (usually OK
    for unprivileged ping in Debian). Reports the
    largest payload that got through."""
    host = validate_target(target)
    tool = _proc.which("ping")
    if not tool and runner is None:
        return {"tool": "mtu", "available": False,
                "detail": "ping not present"}
    ok_sizes = []
    for size in (56, 512, 1024, 1400, 1472):
        argv = [tool or "ping", "-c", "1", "-W", "2",
                "-M", "do", "-s", str(size), host]
        try:
            rc, _out, _err = _proc.run(
                argv, timeout=10, runner=runner)
        except _proc.ProcError:
            break
        if rc == 0:
            ok_sizes.append(size)
    audit.history("diag.mtu", host)
    best = max(ok_sizes) if ok_sizes else None
    return {"tool": "mtu", "available": True,
            "target": host,
            "largest_payload_ok": best,
            "implied_mtu": (best + 28) if best else None,
            "detail": "payload + 28 bytes (IP+ICMP "
                      "headers) ≈ MTU; ICMP filtering "
                      "can skew results"}


def wifi_signal(runner=None):
    scan = _nm.wifi_scan(runner=runner)
    return {"tool": "wifi-signal",
            "available": scan["available"],
            "networks": scan.get("networks", []),
            "detail": scan.get("detail")}


def run_all(target="127.0.0.1", runner=None):
    """Standard battery: ping loopback-friendly set."""
    results = {}
    for name, fn in (
            ("ping", lambda: ping(target, runner=runner)),
            ("dns", lambda: dns_lookup(target)),
            ("ip", lambda: ip_config(runner=runner)),
            ("route", lambda: route_inspection(
                runner=runner))):
        try:
            results[name] = fn()
        except DiagError as exc:
            results[name] = {"tool": name, "ok": False,
                             "detail": str(exc)}
    return {"target": target, "results": results,
            "recorded": True}
