"""Gaming performance tools for Dayo OS (Phase 18).

Detection of GameMode, MangoHud, Gamescope and vkBasalt, plus
launch-plan construction (argv + environment) that *wraps* a
game command with whatever tools are actually installed and
enabled. Optimizations are reversible by construction (they
are per-launch wrappers, not system changes), nothing is
overclocked, and no security service is ever touched.

FPS/frame-time figures come from MangoHud's overlay when it
is installed — Dayo Gaming never invents FPS numbers itself.
CPU/RAM/temperature summaries delegate to the Phase 13
Performance Center engine.
"""

import os
import shutil

_TOOL_BINARIES = {
    "gamemode": ("gamemoderun", "GameMode (Feral Interactive)"),
    "mangohud": ("mangohud", "MangoHud overlay"),
    "gamescope": ("gamescope", "Gamescope (Valve compositor)"),
    "vkbasalt": ("vkbasalt", "vkBasalt (Vulkan post-processing)"),
}


def tool_statuses():
    out = {}
    for key, (binary_name, label) in _TOOL_BINARIES.items():
        binary = shutil.which(binary_name)
        out[key] = {
            "id": key, "name": label, "binary_name": binary_name,
            "available": binary is not None,
            "binary": binary or "",
            "detail": (f"{label} found ({binary})" if binary else
                       f"{label} not installed"),
        }
    return out


def _perf_engine():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_perf import engine as perf  # noqa: PLC0415
    return perf


def system_summary():
    """Live CPU/RAM/temperature/power subset (Phase 13 data)."""
    try:
        overview = _perf_engine().overview()
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Performance Center unavailable: {exc}"}
    temps = overview.get("temperatures") or {}
    temp_values = []
    if isinstance(temps, dict):
        for value in temps.values():
            if isinstance(value, (int, float)):
                temp_values.append(value)
    return {
        "available": True,
        "cpu_model": overview.get("cpu_info"),
        "memory": overview.get("memory"),
        "load": overview.get("load"),
        "max_temperature_c": max(temp_values) if temp_values else None,
        "power_profile": overview.get("profile"),
        "note": ("Live figures from Dayo Performance Center. "
                 "FPS/frame-time come from the MangoHud overlay "
                 "during play (see fps_status)."),
    }


def fps_status():
    tools = tool_statuses()
    mangohud = tools["mangohud"]
    if mangohud["available"]:
        return {"available": True,
                "detail": "MangoHud installed — enable the "
                          "overlay in launch options; FPS and "
                          "frame times render in-game.",
                "tool": "mangohud"}
    return {"available": False,
            "detail": "No FPS overlay available (MangoHud not "
                      "installed). Dayo Gaming does not invent "
                      "FPS figures.",
            "tool": "mangohud"}


def build_launch_plan(game_argv, options=None, tools=None):
    """Wrap a game argv with the enabled+installed tools.

    Returns {argv, env, applied[], skipped[]} — skipped entries
    explain exactly why a requested tool was not applied.
    """
    options = options or {}
    tools = tools if tools is not None else tool_statuses()
    if not game_argv:
        raise ValueError("game_argv must be a non-empty list")
    argv = list(game_argv)
    env = {}
    applied, skipped = [], []

    def wants(key):
        return bool(options.get(f"use_{key}", False))

    if wants("gamescope"):
        if tools["gamescope"]["available"]:
            extra = []
            for tok in str(options.get("gamescope_args", "")
                           ).split():
                extra.append(tok)
            argv = [tools["gamescope"]["binary"]] + extra + \
                ["--"] + argv
            applied.append("gamescope")
        else:
            skipped.append("gamescope: not installed")
    if wants("gamemode"):
        if tools["gamemode"]["available"]:
            argv = [tools["gamemode"]["binary"]] + argv
            applied.append("gamemode")
        else:
            skipped.append("gamemode: not installed")
    if wants("mangohud"):
        if tools["mangohud"]["available"]:
            env["MANGOHUD"] = "1"
            applied.append("mangohud")
        else:
            skipped.append("mangohud: not installed")
    if wants("vkbasalt"):
        if tools["vkbasalt"]["available"]:
            env["ENABLE_VKBASALT"] = "1"
            applied.append("vkbasalt")
        else:
            skipped.append("vkbasalt: not installed")
    return {"argv": argv, "env": env, "applied": applied,
            "skipped": skipped,
            "note": ("Launch wrappers only — nothing here "
                     "changes system settings, overclocks "
                     "hardware, or disables security services.")}
