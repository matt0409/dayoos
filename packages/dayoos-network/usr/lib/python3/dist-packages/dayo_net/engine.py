"""Network Center engine façade (Phase 25).

Coordinates inventory, Wi-Fi/Ethernet/DNS/firewall/VPN/
proxy/hotspot/advanced operations and AI intents.
Design rules honoured throughout: actual system data
only, structured argv, confirmation before disruptive
changes, backups+rollback around risky applies, and
Security Center remains the single firewall executor.
"""

import json
import re

from . import (audit, config as _cfg, diagnostics, dns as _dns,
               ethernet, firewall as _fw, hotspot, monitor,
               nmcli as _nm, proc as _proc, proxy as _proxy,
               speedtest, sysinfo, vpn, wifi)

ENGINE_NAME = "dayo-network"
ENGINE_VERSION = "1.0.0"


def _redact_env_proxy():
    import os
    out = {}
    for key in ("http_proxy", "https_proxy", "all_proxy",
                "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        value = os.environ.get(key)
        if value:
            out[key] = value.split("@")[-1] \
                if "@" in value else value
    return out


def overview(runner=None):
    ifaces = sysinfo.interfaces(runner=runner)
    routes = sysinfo.routes(runner=runner)
    counters = sysinfo.counters()
    return {
        "engine": ENGINE_NAME, "version": ENGINE_VERSION,
        "interfaces": ifaces,
        "routes": routes,
        "default_gateway": sysinfo.default_gateway(
            routes),
        "wifi": wifi.status(runner=runner),
        "dns": _dns.active(runner=runner),
        "firewall": _fw.status(runner=runner),
        "vpn": {**vpn.tech_status(runner=runner),
                "profiles": vpn.profiles(
                    runner=runner)["profiles"]},
        "proxy_env": _redact_env_proxy(),
        "counters": counters,
        "system_uptime_s": monitor.system_uptime_s(),
        "detail": "all values read live from /sys, "
                  "/proc, iproute2 and NetworkManager; "
                  "absent tools are reported, not "
                  "simulated",
    }


def why_disconnected(runner=None):
    ifaces = sysinfo.interfaces(runner=runner)
    routes = sysinfo.routes(runner=runner)
    default = sysinfo.default_gateway(routes)
    detected, possible = [], []
    link_ifaces = [i for i in ifaces
                   if i["kind"] != "loopback"]
    up = [i for i in link_ifaces
          if (i.get("operstate") or "").lower() == "up"]
    if not link_ifaces:
        detected.append(
            "no non-loopback network interface exists "
            "on this system")
        possible.append(
            "no NIC/USB adapter, or driver/firmware "
            "missing (see Device Manager)")
    elif not up:
        detected.append(
            "all physical interfaces are DOWN: "
            + ", ".join(i["name"] for i in link_ifaces))
        possible.append(
            "cable unplugged, Wi-Fi radio off, or "
            "interface disabled in NetworkManager / "
            "airplane mode")
    radio = None
    if _nm.available(runner) or runner is not None:
        try:
            radio = _nm.radio_wifi(runner=runner)["radio"]
        except _nm.NmError:
            radio = None
    if radio == "disabled":
        detected.append("Wi-Fi radio is disabled")
        possible.append("airplane mode / radio switch")
    if default is None:
        detected.append("no default route configured")
        possible.append(
            "DHCP failed or static config has no "
            "gateway; check the active connection's "
            "IPv4 settings")
    conf = _dns.read_resolv_conf()
    if not conf["servers"]:
        detected.append(
            "no DNS servers in /etc/resolv.conf")
        possible.append(
            "connection has no DNS (DHCP option missing) "
            "or a custom-DNS change cleared them")
    checks = {
        "interfaces_up": [i["name"] for i in up],
        "wifi_radio": radio,
        "default_gateway": default,
        "dns_servers": conf["servers"],
    }
    if (default or {}).get("gateway"):
        ping_res = diagnostics.ping(
            default["gateway"], count=2, timeout_s=3,
            runner=runner)
        checks["gateway_ping"] = {
            "ok": ping_res.get("ok"),
            "loss_percent": ping_res.get("loss_percent"),
            "detail": ping_res.get("detail"),
        }
        if ping_res.get("ok") is False:
            detected.append(
                f"default gateway {default['gateway']} "
                f"does not answer ping")
            possible.append(
                "gateway/router down, wrong gateway, or "
                "ICMP filtered (ping silence != no route)")
    if detected:
        possible.append(
            "VPN/firewall rules blocking traffic — "
            "check VPN status and Security Center")
    return {
        "connected_likely": not detected,
        "detected_problems": detected,
        "possible_causes": possible,
        "checks": checks,
        "note": "detected = measured on this system; "
                "possible causes are hypotheses to "
                "verify, not conclusions",
    }


def handle_intent(text, confirm=False, runner=None):
    low = (text or "").lower()
    if "disconnect" in low and ("internet" in low
                                or "network" in low
                                or "online" in low):
        return {"intent": "why_disconnected",
                "executed": True,
                **why_disconnected(runner=runner)}
    if "dns" in low:
        return {"intent": "dns_status", "executed": True,
                "dns": _dns.active(runner=runner)}
    if "vpn" in low:
        return {"intent": "vpn_status", "executed": True,
                "tech": vpn.tech_status(runner=runner),
                "profiles": vpn.profiles(
                    runner=runner)}
    if "signal" in low or ("wi-fi" in low
                           or "wifi" in low) \
            and "signal" in low:
        return {"intent": "wifi_signal",
                "executed": True,
                **diagnostics.wifi_signal(
                    runner=runner)}
    if "diagnostic" in low:
        target = "127.0.0.1"
        m = re.search(r"diagnostic(?:s)?\s+(?:for|on)\s+"
                      r"(\S+)", low)
        if m:
            target = m.group(1)
        return {"intent": "diagnostics",
                "executed": True,
                **diagnostics.run_all(
                    target=target, runner=runner)}
    if "saved" in low and "connect" in low:
        m = re.search(r"network\s+(.+)$", text,
                      re.IGNORECASE)
        name = m.group(1).strip(" .\"'") if m else ""
        if not name:
            return {"intent": "connect_saved_wifi",
                    "executed": False,
                    "detail": "name the saved network: "
                              "'connect to my saved Wi-Fi "
                              "network <SSID>'"}
        if not confirm:
            return {"intent": "connect_saved_wifi",
                    "executed": False,
                    "needs_confirmation": True,
                    "name": name,
                    "detail": "connecting may drop the "
                              "current connection; "
                              "confirm to proceed"}
        result = wifi.connect_saved(name, confirm=True,
                                    runner=runner)
        return {"intent": "connect_saved_wifi",
                "executed": True, **result}
    if "speed" in low or "bandwidth" in low:
        return {"intent": "speed_test",
                "executed": False,
                "needs_confirmation": True,
                "detail": "speed tests contact an "
                          "external server and use "
                          "bandwidth; run "
                          "`dayo-net speedtest <url> "
                          "--yes` with a chosen server"}
    if "network status" in low or low.strip() in (
            "status", "network"):
        return {"intent": "status", "executed": True,
                "overview": overview(runner=runner)}
    if "explain" in low:
        return {"intent": "explain", "executed": False,
                **explain_with_ai(
                    "network message", {"request": text})}
    return {"intent": "unknown", "executed": False,
            "detail": "supported: 'show my network "
                      "status', 'why is my internet "
                      "disconnected', 'check my DNS "
                      "configuration', 'show my Wi-Fi "
                      "signal strength', 'connect to my "
                      "saved Wi-Fi network <SSID>', "
                      "'check my VPN status', 'run a "
                      "network diagnostic [for <host>]', "
                      "'explain this connection error'"}


def explain_with_ai(topic, payload, language=""):
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_ai import engine as ai  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Dayo AI unavailable: {exc}"}
    try:
        assistant = ai.Assistant()
        report = assistant.status_report()
        usable = [p for p in report.get("providers", [])
                  if p.get("enabled") and p.get("available")]
        if not usable:
            return {"available": False,
                    "detail": "no Dayo AI provider "
                              "enabled — use "
                              "`dayo-net doctor` / "
                              "`why-disconnected` "
                              "output instead (model "
                              "language support varies)"}
        lang_note = (f" Respond in {language}."
                     if language else "")
        prompt = (
            f"Explain this Dayo OS networking {topic} "
            f"in simple language.{lang_note} Distinguish "
            f"detected problems from possible causes. "
            f"Suggest only safe next steps; never ask to "
            f"run shell commands:\n"
            + json.dumps(payload, default=str)[:3000])
        result = assistant.ask(prompt)
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer")
                      or result.get("text")
                      or result.get("content") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "language": language or "model default",
                "note": "AI text only — no network "
                        "setting was changed."}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}
