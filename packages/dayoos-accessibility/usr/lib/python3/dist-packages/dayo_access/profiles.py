"""Accessibility profiles (Phase 23, §11).

Built-in profiles map to real settings subsets (+ extras
such as screen-reader autostart). Custom profiles persist
in the Dayo config. Import validates strictly: unknown
setting keys, wrong types, or out-of-range values reject
the whole file before anything is applied (§11/§16).
"""

import json
from pathlib import Path

from . import audit, config as _cfg
from . import settings as _settings

BUILTIN_PROFILES = {
    "standard": {"settings": {}, "extras": {},
                 "description": "Platform defaults"},
    "low_vision": {
        "settings": {"text_scale": 1.5,
                     "interface_scale": 1.25,
                     "cursor_size": 48,
                     "focus_ring_width": 3},
        "extras": {},
        "description": "Larger text, larger cursor, "
                       "stronger focus ring"},
    "high_contrast": {
        "settings": {"high_contrast": True,
                     "text_scale": 1.25,
                     "cursor_size": 36},
        "extras": {},
        "description": "High-contrast theme + larger text"},
    "screen_reader": {
        "settings": {"text_scale": 1.25},
        "extras": {"screen_reader_autostart": True},
        "description": "Orca autostart at login + larger "
                       "text"},
    "hearing": {
        "settings": {},
        "extras": {"visual_alerts": True},
        "description": "Visual notification alerts"},
    "motor": {
        "settings": {"sticky_keys": True,
                     "slow_keys": False,
                     "key_repeat_delay": 1000,
                     "double_click_ms": 700},
        "extras": {},
        "description": "Sticky keys, slower repeat, "
                       "gentler double-click"},
    "reduced_motion": {
        "settings": {"reduced_motion": True,
                     "reduced_transparency": True},
        "extras": {},
        "description": "Minimal animation and blur"},
    "simplified": {
        "settings": {"reduced_motion": True},
        "extras": {"simplified_notifications": True,
                   "simple_explanations": True},
        "description": "Calm notifications + plain-"
                       "language explanations"},
}


def all_profiles(state=None):
    state = state or _cfg.load_state()
    profiles = {}
    for name, profile in BUILTIN_PROFILES.items():
        profiles[name] = {**profile, "builtin": True}
    for name, profile in (state.get("custom_profiles")
                          or {}).items():
        profiles[name] = {**profile, "builtin": False}
    return profiles


def get_profile(name, state=None):
    profiles = all_profiles(state)
    if name not in profiles:
        raise ValueError(f"unknown profile {name!r}")
    return profiles[name]


def _validate_profile(data):
    if not isinstance(data, dict):
        raise ValueError("profile must be an object")
    settings_raw = data.get("settings") or {}
    clean, errors = _settings.validate_dict(settings_raw)
    if errors:
        raise ValueError("invalid profile settings: "
                         + "; ".join(errors))
    extras_raw = data.get("extras") or {}
    allowed_extras = {"screen_reader_autostart",
                      "visual_alerts",
                      "simplified_notifications",
                      "simple_explanations"}
    extras = {}
    for key, value in extras_raw.items():
        if key not in allowed_extras:
            raise ValueError(f"unknown profile extra "
                             f"{key!r}")
        if not isinstance(value, bool):
            raise ValueError(f"extra {key!r} must be "
                             f"true/false")
        extras[key] = value
    description = data.get("description", "")
    if not isinstance(description, str) or len(description) > 300:
        description = str(description)[:300]
    return {"settings": clean, "extras": extras,
            "description": description}


def create_profile(name, settings, extras=None,
                   description="", state=None, save=None):
    name = (name or "").strip()
    if not name or len(name) > 40:
        raise ValueError("profile name must be 1-40 chars")
    if name in BUILTIN_PROFILES:
        raise ValueError(f"{name!r} is a built-in profile "
                         f"— choose another name")
    profile = _validate_profile(
        {"settings": settings, "extras": extras or {},
         "description": description})
    state = state or _cfg.load_state()
    state.setdefault("custom_profiles", {})[name] = profile
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    audit.record("profile.created", name)
    return profile


def rename_profile(old, new, state=None, save=None):
    state = state or _cfg.load_state()
    customs = state.get("custom_profiles") or {}
    if old not in customs:
        raise ValueError(f"custom profile {old!r} not found "
                         f"(built-ins cannot be renamed)")
    new = (new or "").strip()
    if not new or new in BUILTIN_PROFILES or new in customs:
        raise ValueError("new name unavailable")
    customs[new] = customs.pop(old)
    if state.get("active_profile") == old:
        state["active_profile"] = new
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    audit.record("profile.renamed", f"{old} -> {new}")
    return customs[new]


def delete_profile(name, state=None, save=None):
    state = state or _cfg.load_state()
    customs = state.get("custom_profiles") or {}
    if name not in customs:
        raise ValueError(f"custom profile {name!r} not "
                         f"found (built-ins cannot be "
                         f"deleted)")
    del customs[name]
    if state.get("active_profile") == name:
        state["active_profile"] = None
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    audit.record("profile.deleted", name)
    return {"deleted": name}


def export_profile(name, path, state=None):
    profile = get_profile(name, state)
    payload = {"dayo-accessibility-profile": 1,
               "name": name,
               "settings": profile.get("settings") or {},
               "extras": profile.get("extras") or {},
               "description": profile.get("description",
                                          "")}
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2) + "\n")
    audit.record("profile.exported", name, path=str(target))
    return {"exported": str(target), "profile": name}


def import_profile(path, as_name=None, state=None,
                   save=None):
    """Validate then store as a custom profile. Nothing is
    applied by import itself (engine.switch_profile does
    that after review)."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read profile file: "
                         f"{exc}") from exc
    if not isinstance(data, dict) or data.get(
            "dayo-accessibility-profile") != 1:
        raise ValueError("not a Dayo accessibility "
                         "profile file (missing marker)")
    profile = _validate_profile(data)
    name = (as_name or data.get("name") or "imported") \
        .strip()
    state = state or _cfg.load_state()
    customs = state.setdefault("custom_profiles", {})
    if name in BUILTIN_PROFILES:
        name = name + "-custom"
    base, counter = name, 2
    while name in customs:
        name = f"{base}-{counter}"
        counter += 1
    customs[name] = profile
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    audit.record("profile.imported", name, path=str(path))
    return {"imported_as": name, "profile": profile}
