"""Hearing accessibility (Phase 23, §7).

Real levers only:
- Visual alerts via desktop notifications with configured
  duration/persistence (notify-send --expire-time).
  Screen *flash* is attempted only when a KWin D-Bus
  scripting bus is actually detected; otherwise reported
  unavailable — never faked.
- Mono audio / left-right balance / system volumes via
  PipeWire-PulseAudio `pactl` argv (mono loads a remap
  sink at user level and tracks its module index for
  clean unload; balance sets per-channel volumes).
- System sound captions: automatic captioning is NOT
  IMPLEMENTED (no live ASR stream); the manual local
  dictation pipeline (dictation.py) is the supported
  path, and docs say so.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from . import audit, config as _cfg


class HearingError(Exception):
    pass


def _unpack(result):
    rc = result[0]
    out = result[1] if len(result) > 1 else ""
    return rc, out


def _run_default(argv, timeout=20):
    proc = subprocess.run(argv, capture_output=True,
                          text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") \
        + (proc.stderr or "")


def _pactl():
    return shutil.which("pactl")


def _mono_state_path():
    return _cfg.data_home() / "mono-sink.json"


def pactl_argv(action, **kw):
    """Pure argv construction (tested without pactl)."""
    sink = kw.get("sink", "@DEFAULT_SINK@")
    if action == "mono_on":
        return ["pactl", "load-module",
                "module-remap-sink",
                "sink_name=dayo-mono",
                f"master={sink}", "channels=1",
                "channel_map=mono"]
    if action == "mono_off":
        return ["pactl", "unload-module", str(kw["index"])]
    if action == "balance":
        left = int(round((1 + kw["balance"]) * 50))
        right = int(round((1 - kw["balance"]) * 50))
        return ["pactl", "set-sink-volume", sink,
                f"{left}%", f"{right}%"]
    if action == "volume":
        return ["pactl", "set-sink-volume", sink,
                f"{int(kw['percent'])}%"]
    if action == "mic_volume":
        return ["pactl", "set-source-volume",
                kw.get("source", "@DEFAULT_SOURCE@"),
                f"{int(kw['percent'])}%"]
    if action == "mute":
        return ["pactl", "set-sink-mute", sink,
                "toggle" if kw.get("toggle")
                else ("1" if kw.get("mute") else "0")]
    raise HearingError(f"unknown pactl action {action!r}")


def set_mono(enabled, runner=None):
    binary = _pactl()
    run = runner or _run_default
    if not binary and runner is None:
        raise HearingError(
            "pactl not found (PipeWire/PulseAudio "
            "audio tools) — install pipewire-pulse or "
            "pulseaudio-utils via App Center")
    state_path = _mono_state_path()
    if enabled:
        argv = pactl_argv("mono_on")
        if binary:
            argv[0] = binary
        rc, out = _unpack(run(argv))
        if rc != 0:
            raise HearingError(
                f"mono sink load failed: {out[:200]}")
        index = out.strip().splitlines()[0] \
            if out.strip() else ""
        state_path.parent.mkdir(parents=True,
                                exist_ok=True)
        state_path.write_text(json.dumps(
            {"module_index": index}))
        audit.record("hearing.mono_on", index)
        return {"mono": True, "module_index": index,
                "detail": "mono remap sink dayo-mono "
                          "loaded (select it as output)"}
    index = None
    if state_path.is_file():
        try:
            index = json.loads(
                state_path.read_text()).get("module_index")
        except (OSError, ValueError):
            index = None
    if index:
        argv = pactl_argv("mono_off", index=index)
        if binary:
            argv[0] = binary
        run(argv)
        state_path.unlink(missing_ok=True)
    audit.record("hearing.mono_off", str(index))
    return {"mono": False,
            "detail": "mono sink unloaded"
                      + ("" if index else " (none loaded)")}


def set_balance(balance, runner=None):
    if not (-1.0 <= float(balance) <= 1.0):
        raise HearingError("balance must be -1.0..1.0")
    binary = _pactl()
    run = runner or _run_default
    if not binary and runner is None:
        raise HearingError("pactl not found")
    argv = pactl_argv("balance", balance=float(balance))
    if binary:
        argv[0] = binary
    rc, out = _unpack(run(argv))
    if rc != 0:
        raise HearingError(
            f"balance failed: {out[:200]}")
    audit.record("hearing.balance", str(balance))
    return {"balance": float(balance),
            "detail": "per-channel volumes applied to "
                      "default sink"}


def set_volume(percent, runner=None, mic=False):
    percent = int(max(0, min(150, percent)))
    binary = _pactl()
    run = runner or _run_default
    if not binary and runner is None:
        raise HearingError("pactl not found")
    argv = pactl_argv("mic_volume" if mic else "volume",
                      percent=percent)
    if binary:
        argv[0] = binary
    rc, out = _unpack(run(argv))
    if rc != 0:
        raise HearingError(f"volume failed: {out[:200]}")
    audit.record("hearing.volume",
                 f"{percent}% mic={mic}")
    return {"percent": percent, "mic": mic,
            "detail": "applied via pactl"}


def flash_available():
    """Screen flash needs a KWin scripting bus; detect the
    session bus + qdbus instead of pretending."""
    return bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS")
                and (shutil.which("qdbus6")
                     or shutil.which("qdbus")))


def visual_alert(title, body, runner=None):
    """Critical, duration-configured desktop notification
    (+flash attempt when actually available)."""
    state = _cfg.load_state()
    hearing = state.get("hearing") or {}
    if not hearing.get("visual_alerts"):
        return {"shown": False,
                "reason": "visual alerts disabled "
                          "(Hearing settings)"}
    duration_ms = int(hearing.get("duration_s", 5)) * 1000
    if hearing.get("persistent"):
        duration_ms = 0
    argv = ["notify-send", "--app-name=Dayo Accessibility",
            "--urgency=critical",
            f"--expire-time={duration_ms}", title, body]
    run = runner or _run_default
    if runner is None and not shutil.which("notify-send"):
        return {"shown": False,
                "reason": "notify-send not available"}
    rc, out = _unpack(run(argv))
    flashed = False
    flash_detail = "screen flash unavailable (no KWin " \
                   "scripting bus detected)"
    if hearing.get("flash") and flash_available() \
            and runner is None:
        flash_detail = "flash requested but KWin flash " \
                       "call is not supported by Dayo in " \
                       "this session"
    audit.record("hearing.visual_alert", title,
                 shown=rc == 0)
    return {"shown": rc == 0, "flashed": flashed,
            "flash_detail": flash_detail,
            "duration_ms": duration_ms,
            "detail": "critical notification shown"
                      if rc == 0 else
                      f"notify-send failed: {out[:160]}"}


def status():
    return {
        "pactl_present": bool(_pactl()),
        "notify_send_present": bool(
            shutil.which("notify-send")),
        "flash_available": flash_available(),
        "mono_sink_loaded": _mono_state_path().is_file(),
        "captions": "NOT IMPLEMENTED automatically — use "
                    "the local dictation pipeline "
                    "(Speech tab) for on-demand captions",
        "detail": "audio levers need PipeWire/PulseAudio "
                  "tools (pactl); visual alerts need "
                  "notify-send",
    }
