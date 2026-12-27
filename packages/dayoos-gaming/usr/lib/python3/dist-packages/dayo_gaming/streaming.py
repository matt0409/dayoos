"""Game streaming status for Dayo Gaming (Phase 18).

Detection and safety guidance for Sunshine (host), Moonlight
(client) and Steam Remote Play (via Steam). Dayo Gaming never
starts these services, opens ports, or touches firewall
rules: remote access stays opt-in, LAN-scoped by default,
and authenticated by the tools themselves. Configuration
files are read (presence of auth material is noted, values
are never printed).
"""

import re
import shutil
from pathlib import Path

_SUNSHINE_CONF = Path.home() / ".config" / "sunshine" / "sunshine.conf"


def _which(name):
    return shutil.which(name)


def parse_sunshine_conf(text):
    """Parse key=value sunshine.conf (values kept private)."""
    settings = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, value = line.partition("=")
            settings[key.strip()] = value.strip()
    return settings


def sunshine_status(conf_path=None):
    binary = _which("sunshine")
    conf = Path(conf_path) if conf_path else _SUNSHINE_CONF
    settings = {}
    if conf.is_file():
        try:
            settings = parse_sunshine_conf(
                conf.read_text(errors="ignore"))
        except OSError:
            settings = {}
    warnings = []
    if settings.get("address_family") == "ipv6":
        warnings.append("address_family=ipv6 — ensure your "
                        "router/firewall posture matches before "
                        "reaching this host from other networks.")
    if "username" not in settings and "password" not in settings \
            and settings:
        warnings.append(
            "No web-UI credentials found in sunshine.conf — "
            "set a username/password before pairing clients "
            "(pairing codes also authenticate the first client).")
    if conf.is_file() and not binary:
        warnings.append("Config exists but the sunshine binary "
                        "was not found on PATH.")
    return {
        "id": "sunshine", "name": "Sunshine (stream host)",
        "available": binary is not None, "binary": binary or "",
        "config_present": conf.is_file(),
        "config_path": str(conf),
        # Only non-secret facts are surfaced.
        "port_configured": ("port" in settings),
        "auth_configured": ("username" in settings
                            or "password" in settings),
        "warnings": warnings,
        "detail": (f"Sunshine found ({binary})" if binary else
                   "Sunshine not installed — install from "
                   "LizardByte releases; Dayo Gaming does not "
                   "bundle or auto-start it."),
    }


def moonlight_status():
    binary = _which("moonlight") or _which("moonlight-qt")
    return {
        "id": "moonlight", "name": "Moonlight (stream client)",
        "available": binary is not None, "binary": binary or "",
        "detail": (f"Moonlight found ({binary})" if binary else
                   "Moonlight not installed — install from "
                   "moonlight-stream.org; pair only with hosts "
                   "on your trusted LAN."),
    }


def steam_remote_play_status(steam_available=False):
    return {
        "id": "steam-remote-play",
        "name": "Steam Remote Play",
        "available": bool(steam_available),
        "detail": ("Available through Steam itself "
                   "(Steam → Settings → Remote Play) when Steam "
                   "is installed." if steam_available else
                   "Needs Steam; enable it inside Steam's own "
                   "settings (Dayo Gaming does not toggle it)."),
    }


def streaming_report(steam_available=False, conf_path=None):
    return {
        "sunshine": sunshine_status(conf_path),
        "moonlight": moonlight_status(),
        "steam_remote_play": steam_remote_play_status(
            steam_available),
        "policy": ("Streaming services are never auto-started "
                   "and never exposed to the public internet by "
                   "Dayo Gaming. Keep Sunshine/Moonlight on "
                   "your LAN, require their pairing/password "
                   "authentication, and do not port-forward "
                   "without understanding the risk."),
    }
