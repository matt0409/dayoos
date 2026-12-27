"""Gaming Mode for Dayo OS (Phase 18).

A reversible, consent-gated session profile:

- records the current power profile and launch-option
  defaults, then switches to the gaming profile (via the
  Phase 13 Performance Center's own confirmed API),
- does NOT kill processes/services, does NOT touch firewall
  or any security control, does NOT overclock anything,
- restore() puts the recorded profile and launch defaults
  back exactly.

State lives in ``~/.local/share/dayoos-gaming/gaming-mode.json``.
"""

import copy
import json
import time
from pathlib import Path

from . import config as _cfg


class GamingModeError(Exception):
    pass


def _state_path():
    return _cfg.data_home() / "gaming-mode.json"


def _load_state():
    try:
        data = json.loads(_state_path().read_text())
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_state(state):
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(path)


def _perf():
    import sys
    sys.path.insert(0, "/usr/lib/python3/dist-packages")
    from dayo_perf import engine as perf  # noqa: PLC0415
    return perf


def status():
    state = _load_state()
    if state.get("active"):
        return {"active": True,
                "applied_at": state.get("applied_at"),
                "previous_profile": state.get("previous_profile"),
                "previous_launch": state.get("previous_launch"),
                "note": "Gaming Mode is active. Restore returns "
                        "your previous profile and launch "
                        "defaults."}
    return {"active": False,
            "note": "Gaming Mode is off. Applying it records "
                    "your current power profile + launch "
                    "defaults first, so Restore is exact."}


def apply(config=None, perf=None, confirm=True):
    """Enter Gaming Mode. `confirm` mirrors Dayo audit rules:
    the caller (GUI dialog / CLI --yes) must have confirmed;
    profile_set itself also re-checks confirmation."""
    if not confirm:
        raise GamingModeError(
            "Gaming Mode requires explicit confirmation")
    state = _load_state()
    if state.get("active"):
        return {"already_active": True, **status()}
    cfg = config if config is not None else _cfg.load_config()
    perf = perf or _perf()
    previous_profile = None
    profile_note = "power profile unchanged (engine unavailable)"
    try:
        previous_profile = perf.profile_current()
        target = (cfg.get("gaming_mode", {}) or {}).get(
            "power_profile", "performance")
        result = perf.profile_set(target, confirm=True)
        previous_profile = result.get("previous",
                                      previous_profile)
        profile_note = f"power profile set to {target}"
        if previous_profile is None:
            profile_note += (" (no previous profile reported — "
                             "restore will keep the gaming "
                             "profile and say so)")
    except Exception as exc:  # noqa: BLE001
        profile_note = f"power profile not changed: {exc}"
    # Launch defaults are recorded (not changed) so Restore can
    # put them back verbatim if the user tweaks them mid-session.
    previous_launch = copy.deepcopy(cfg.get("launch", {}))
    state = {
        "active": True,
        "applied_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                    time.gmtime()),
        "previous_profile": previous_profile,
        "previous_launch": previous_launch,
        "profile_note": profile_note,
    }
    _save_state(state)
    return {"applied": True, "profile_note": profile_note,
            "active": True, "previous_profile": previous_profile}


def restore(config=None, perf=None, confirm=True):
    """Leave Gaming Mode, restoring the recorded snapshot."""
    if not confirm:
        raise GamingModeError(
            "restoring Gaming Mode requires confirmation")
    state = _load_state()
    if not state.get("active"):
        raise GamingModeError("Gaming Mode is not active")
    cfg = config if config is not None else _cfg.load_config()
    perf = perf or _perf()
    notes = []
    previous = state.get("previous_profile")
    if previous:
        try:
            perf.profile_set(previous, confirm=True)
            notes.append(f"power profile restored to {previous}")
        except Exception as exc:  # noqa: BLE001
            notes.append(f"power profile restore failed: {exc}")
    else:
        notes.append("no previous power profile was recorded; "
                     "leaving the current profile as-is")
    previous_launch = state.get("previous_launch")
    if isinstance(previous_launch, dict):
        cfg["launch"] = previous_launch
        _cfg.save_config(cfg)
        notes.append("launch defaults restored")
    _save_state({"active": False})
    return {"restored": True, "notes": notes, "active": False}
