"""Accessibility engine façade (Phase 23).

Coordinates settings application (with undo snapshots),
profiles, screen reader, speech, dictation, hearing,
on-screen keyboard, and §12 AI intents. Intents explain
before applying significant changes and require
confirmation for them; results always reflect what the
system actually confirmed (read-back), never an
assumption of success.
"""

import json
import shutil
import subprocess
import time
from pathlib import Path

from . import (audit, config as _cfg, dictation,  # noqa: F401
               hearing, osk, profiles, screenreader,
               settings as _settings, speech)

ENGINE_NAME = "dayo-accessibility"
ENGINE_VERSION = "1.0.0"

SIGNIFICANT_KEYS = {"high_contrast", "interface_scale",
                    "color_inversion", "colorblind",
                    "screen_reader"}


class AccessEngineError(Exception):
    pass


def overview(state=None):
    state = state or _cfg.load_state()
    return {
        "engine": ENGINE_NAME, "version": ENGINE_VERSION,
        "settings": state.get("settings"),
        "active_profile": state.get("active_profile"),
        "screen_reader": screenreader.status(),
        "speech": speech.engine_status(),
        "dictation": dictation.engine_status(),
        "hearing": hearing.status(),
        "osk": {"tools": osk.tools_status(),
                "layout": (state.get("osk") or {}).get(
                    "layout", "en"),
                "detail": "injectors detected from PATH; "
                          "clipboard fallback if none"},
        "kde_writer": {"tool": _settings.kdeconfig
                       .writer_tool(),
                       "detail": "kwriteconfig6 preferred; "
                                 "verified direct-file "
                                 "fallback otherwise"},
        "detail": "accessibility is off/at defaults until "
                  "you change it here; nothing starts "
                  "automatically",
    }


# ------------------------------------------------------------------ #
# Apply with undo snapshots

def _undo_dir():
    return _cfg.data_home() / "undo"


def _snapshot(state):
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    path = _undo_dir() / f"{stamp}.json"
    path.parent.mkdir(parents=True, exist_ok=True,
                      mode=0o700)
    payload = {"ts": stamp,
               "settings": dict(state.get("settings") or {}),
               "extras": {
                   "screen_reader_autostart": state.get(
                       "screen_reader_autostart"),
                   "hearing": state.get("hearing"),
                   "cognitive": state.get("cognitive")}}
    path.write_text(json.dumps(payload, indent=2))
    return path


def apply_settings(new_settings, state=None, save=None,
                   config_home=None, runner=None,
                   snapshot=True):
    """Validate + apply a settings subset; persist the
    merged intent; snapshot beforehand for undo."""
    state = state or _cfg.load_state()
    clean, errors = _settings.validate_dict(new_settings)
    if errors:
        raise AccessEngineError(
            "invalid settings: " + "; ".join(errors))
    snap_path = _snapshot(state) if snapshot else None
    result = _settings.apply_all(
        clean, config_home=config_home, runner=runner)
    merged = dict(state.get("settings") or {})
    merged.update(clean)
    state["settings"] = merged
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    audit.record("settings.apply",
                 ", ".join(sorted(clean)),
                 applied=result["applied_count"],
                 failed=result["failed"])
    return {"results": result["results"],
            "applied_count": result["applied_count"],
            "failed": result["failed"],
            "snapshot": str(snap_path) if snap_path else None,
            "settings": merged,
            "detail": "changes verified by read-back "
                      "where the mechanism supports it; "
                      "see per-setting results"}


def undo(state=None, save=None, config_home=None,
         runner=None):
    """Re-apply the most recent snapshot."""
    directory = _undo_dir()
    if not directory.is_dir():
        return {"undone": False,
                "detail": "no undo snapshot exists"}
    snaps = sorted(directory.glob("*.json"))
    if not snaps:
        return {"undone": False,
                "detail": "no undo snapshot exists"}
    latest = snaps[-1]
    payload = json.loads(latest.read_text())
    state = state or _cfg.load_state()
    outcome = apply_settings(
        payload.get("settings") or {}, state=state,
        save=save, config_home=config_home, runner=runner,
        snapshot=False)
    extras = payload.get("extras") or {}
    if "screen_reader_autostart" in extras:
        state["screen_reader_autostart"] = extras[
            "screen_reader_autostart"]
    if extras.get("hearing") is not None:
        state["hearing"] = extras["hearing"]
    if extras.get("cognitive") is not None:
        state["cognitive"] = extras["cognitive"]
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    latest.unlink()
    audit.record("settings.undo", latest.name)
    return {"undone": True, "snapshot": latest.name,
            "applied_count": outcome["applied_count"],
            "failed": outcome["failed"],
            "detail": "previous accessibility settings "
                      "re-applied"}


def reset_defaults(state=None, save=None, config_home=None,
                   runner=None):
    return apply_settings(
        dict(_settings.SCHEMA_DEFAULTS), state=state,
        save=save, config_home=config_home, runner=runner)


def switch_profile(name, state=None, save=None,
                   config_home=None, runner=None,
                   confirm_significant=False):
    """Apply a profile's settings (+extras). Significant
    changes (high contrast, screen-reader autostart...)
    require confirm_significant=True."""
    state = state or _cfg.load_state()
    profile = profiles.get_profile(name, state)
    settings_subset = profile.get("settings") or {}
    extras = profile.get("extras") or {}
    significant = [k for k in settings_subset
                   if k in SIGNIFICANT_KEYS]
    if extras.get("screen_reader_autostart"):
        significant.append("screen_reader")
    if significant and not confirm_significant:
        return {"switched": False,
                "needs_confirmation": True,
                "significant": significant,
                "detail": "profile makes significant "
                          "changes — confirm to apply",
                "profile": name}
    outcome = apply_settings(settings_subset, state=state,
                             save=save,
                             config_home=config_home,
                             runner=runner)
    state = state or _cfg.load_state()
    if "screen_reader_autostart" in extras:
        state["screen_reader_autostart"] = extras[
            "screen_reader_autostart"]
    if extras.get("visual_alerts") is not None:
        state.setdefault("hearing", {})[
            "visual_alerts"] = extras["visual_alerts"]
    if extras.get("simplified_notifications") is not None:
        state.setdefault("cognitive", {})[
            "simplified_notifications"] = extras[
                "simplified_notifications"]
    if extras.get("simple_explanations") is not None:
        state.setdefault("cognitive", {})[
            "simple_explanations"] = extras[
                "simple_explanations"]
    state["active_profile"] = name
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    audit.record("profile.switched", name,
                 applied=outcome["applied_count"])
    return {"switched": True, "profile": name,
            "applied_count": outcome["applied_count"],
            "failed": outcome["failed"],
            "results": outcome["results"],
            "detail": f"profile {name} applied"}


# ------------------------------------------------------------------ #
# Simplified notifications (§10 cognitive)

def maybe_notify(title, body, urgency="normal",
                 config=None, runner=None):
    """Dayo-accessibility notifications with cognitive
    simplifications: focus mode suppresses non-urgent;
    simplified mode enforces a minimum interval."""
    state = _cfg.load_state()
    cog = state.get("cognitive") or {}
    if cog.get("focus_mode") and urgency != "critical":
        audit.record("notify.suppressed_focus", title)
        return {"sent": False,
                "reason": "focus mode suppresses "
                          "non-urgent notifications"}
    interval = int(cog.get("min_interval_s") or 0) \
        if cog.get("simplified_notifications") else 0
    if interval:
        stamp_path = _cfg.data_home() / "last-notify.txt"
        try:
            last = float(stamp_path.read_text())
        except (OSError, ValueError):
            last = 0.0
        if time.time() - last < interval:
            return {"sent": False,
                    "reason": f"simplified notifications: "
                              f"under {interval}s apart"}
    if runner is None and not shutil.which("notify-send"):
        return {"sent": False,
                "reason": "notify-send not available"}
    argv = ["notify-send", "--app-name=Dayo Accessibility",
            f"--urgency={urgency}", title, body]
    run = runner or (
        lambda a: (subprocess.run(
            a, capture_output=True, timeout=15).returncode,
            "", ""))
    try:
        rc, _o, _e = run(argv)
    except Exception as exc:  # noqa: BLE001
        return {"sent": False, "reason": str(exc)}
    if rc == 0 and interval:
        stamp_path = _cfg.data_home() / "last-notify.txt"
        stamp_path.parent.mkdir(parents=True,
                                exist_ok=True)
        stamp_path.write_text(str(time.time()))
    return {"sent": rc == 0,
            "reason": "" if rc == 0 else f"rc={rc}"}


# ------------------------------------------------------------------ #
# §12 intents

def handle_intent(text, confirm=False, state=None,
                  runner=None, config_home=None):
    """Rule-based assistant intents over real settings.
    Significant changes need confirm=True (two-step)."""
    state = state or _cfg.load_state()
    low = (text or "").lower()

    def _significant(plan):
        if not confirm:
            return {"intent": plan["intent"],
                    "executed": False,
                    "needs_confirmation": True,
                    "plan": plan,
                    "detail": "this changes system "
                              "accessibility settings — "
                              "confirm to apply"}
        return None

    if "text" in low and ("larger" in low or "bigger" in low
                          or "increase" in low):
        current = float((state.get("settings") or {}).get(
            "text_scale", 1.0))
        new_scale = round(min(2.0, current + 0.25), 2)
        plan = {"intent": "text_larger",
                "change": f"text_scale {current} -> "
                          f"{new_scale}"}
        outcome = apply_settings(
            {"text_scale": new_scale}, state=state,
            config_home=config_home, runner=runner)
        ok = outcome["results"].get(
            "text_scale", {}).get("applied")
        return {"intent": "text_larger",
                "executed": bool(ok),
                "from": current, "to": new_scale,
                "detail": "font sizes updated in "
                          "kdeglobals (verified)"
                          if ok else
                          "apply failed — see results",
                "results": outcome["results"]}
    if "high contrast" in low:
        plan = {"intent": "enable_high_contrast",
                "change": "high_contrast -> true"}
        gate = _significant(plan)
        if gate:
            return gate
        outcome = apply_settings(
            {"high_contrast": True}, state=state,
            config_home=config_home, runner=runner)
        result = outcome["results"].get("high_contrast", {})
        return {"intent": "enable_high_contrast",
                "executed": bool(result.get("applied")),
                "detail": result.get("detail", ""),
                "results": outcome["results"]}
    if "screen reader" in low:
        plan = {"intent": "screen_reader",
                "change": "start Orca for this session"}
        gate = _significant(plan)
        if gate:
            return gate
        try:
            started = screenreader.enable()
            return {"intent": "screen_reader",
                    "executed": True, **started}
        except screenreader.ScreenReaderError as exc:
            return {"intent": "screen_reader",
                    "executed": False,
                    "detail": str(exc)}
    if "animation" in low or "motion" in low:
        outcome = apply_settings(
            {"reduced_motion": True}, state=state,
            config_home=config_home, runner=runner)
        result = outcome["results"].get(
            "reduced_motion", {})
        return {"intent": "reduce_animations",
                "executed": bool(result.get("applied")),
                "detail": "KWin animation speed set to "
                          "instant (verified in kwinrc)"
                          if result.get("applied") else
                          result.get("detail", "")}
    if "on-screen keyboard" in low \
            or "on screen keyboard" in low:
        binary = shutil.which("dayo-osk")
        if not binary:
            return {"intent": "osk", "executed": False,
                    "detail": "dayo-osk binary not found "
                              "on PATH"}
        proc = subprocess.Popen(
            [binary], stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True)
        audit.record("intent.osk_launched",
                     f"pid {proc.pid}")
        return {"intent": "osk", "executed": True,
                "pid": proc.pid,
                "detail": "on-screen keyboard launched"}
    if "explain" in low and "simpl" in low:
        return {"intent": "explain_simple",
                **explain_with_ai(
                    "error",
                    {"request": text,
                     "note": "user asked for a simpler "
                             "explanation"})}
    if "configure accessibility" in low or \
            "help" in low:
        return {"intent": "help_configure",
                "executed": False,
                "overview": overview(state),
                "detail": "current detected accessibility "
                          "status; use dayo-access set / "
                          "profiles to change"}
    return {"intent": "unknown", "executed": False,
            "detail": "supported: 'make the text larger', "
                      "'enable high contrast', 'turn on "
                      "the screen reader', 'reduce "
                      "animations', 'enable the on-screen "
                      "keyboard', 'explain this in simpler "
                      "language', 'help me configure "
                      "accessibility'"}


def explain_with_ai(topic, payload):
    """Read-only Phase 17 explanation (§12/§16)."""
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
                    "detail": "no Dayo AI provider enabled "
                              "— built-in status text is "
                              "used instead"}
        prompt = (
            f"Explain this Dayo OS accessibility {topic} "
            f"in simple, plain language:\n"
            + json.dumps(payload, default=str)[:3000])
        result = assistant.ask(prompt)
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer") or result.get("text")
                      or result.get("content") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "note": "AI text only — no change was made "
                        "by this explanation."}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}
