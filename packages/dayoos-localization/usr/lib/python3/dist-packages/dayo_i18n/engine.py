"""Localization engine façade (Phase 24).

Coordinates language chain, independent region, timezone,
keyboard layouts, input method, fonts, packs, and §12 AI
intents. Language changes apply to the real per-user
system (plasma env + KDE Translations) and persist;
coverage numbers are always computed from catalogs.
"""

import json
import re

from . import (audit, config as _cfg, contrib, fonts,  # noqa: F401
               locales, packs, rtl, system, translate)

ENGINE_NAME = "dayo-localization"
ENGINE_VERSION = "1.0.0"

LAYOUT_MAP = {
    "en": "us", "fil": "ph", "es": "es", "fr": "fr",
    "de": "de", "ja": "jp", "ko": "kr", "zh": "cn",
    "ar": "ara", "pt": "br", "hi": "in", "id": "id",
    "nl": "nl", "ru": "ru", "th": "th", "vi": "vn",
    "he": "il",
}


class LocalizationError(Exception):
    pass


def _clean_lang(code):
    base = str(code).strip().split("_")[0].split("-")[0] \
        .lower()
    if not base or not base.isalpha() or len(base) > 3:
        raise LocalizationError(
            f"invalid language code {code!r}")
    return base


def language_catalog():
    """Registry languages with computed coverage."""
    report = contrib.full_report()
    by_lang = report.get("languages") or {}
    rows = []
    for code in sorted(locales.LANGUAGES):
        info = locales.language_info(code)
        coverage = None
        for tag, entry in by_lang.items():
            if tag.split("_")[0] == code:
                coverage = entry["coverage_percent"]
        rows.append({
            "code": code,
            "endonym": info["endonym"],
            "english_name": info["english_name"],
            "direction": info["direction"],
            "scripts": info["scripts"],
            "coverage_percent": coverage,
            "pack_present": coverage is not None,
            # File coverage alone never proves support:
            # native-speaker review + live testing are
            # still required (§17/§20 honesty rule).
            "claimed_supported": False,
            "coverage_note": ("computed from catalog "
                              "files vs the English "
                              "master; human review "
                              "still required"),
            "status": ("translated (computed coverage)"
                       if coverage == 100 else
                       "partial" if coverage else
                       "no pack — English fallback"),
        })
    return {"languages": rows,
            "master_keys": report.get("master_keys"),
            "detail": "coverage is computed from catalog "
                      "files vs the English master; "
                      "100% file coverage still requires "
                      "human review before 'fully "
                      "supported' claims"}


def overview(state=None):
    state = state or _cfg.load_state()
    primary = (state.get("languages") or ["en"])[0]
    return {
        "engine": ENGINE_NAME, "version": ENGINE_VERSION,
        "languages": state.get("languages"),
        "region": state.get("region"),
        "timezone_preference": state.get("timezone") or None,
        "timezone_detected": system.detected_timezone(),
        "keyboard_layouts": state.get("keyboard_layouts"),
        "kde_layouts_now": system.current_kde_layouts(),
        "input_method": state.get("input_method") or None,
        "im_status": system.im_status(),
        "fonts_for_primary": fonts.script_report(primary),
        "packs": packs.list_packs(),
        "coverage": translate.Translator(
            state.get("languages")).coverage(),
        "env": system.current_env_locale(),
        "detail": "language applies per-user at next "
                  "login; region is independent of "
                  "language; English is always fallback",
    }


def set_languages(languages, state=None, save=None,
                  config_home=None):
    cleaned = []
    for code in languages or []:
        base = _clean_lang(code)
        if base not in cleaned:
            cleaned.append(base)
    if not cleaned:
        cleaned = ["en"]
    if "en" not in cleaned:
        cleaned.append("en")
    state = state or _cfg.load_state()
    state["languages"] = cleaned
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    result = system.apply_language(
        state, config_home=config_home)
    translate.install_languages(cleaned)
    audit.record("language.set", ":".join(cleaned))
    return {"languages": cleaned, **result,
            "direction_primary": rtl.layout_direction(
                cleaned[0])}


def set_region(region, state=None, save=None,
               config_home=None):
    region = str(region or "").strip().upper()
    if not (len(region) == 2 and region.isalpha()):
        raise LocalizationError(
            f"invalid region {region!r} (expected ISO "
            f"2-letter code like PH, US, DE)")
    state = state or _cfg.load_state()
    state["region"] = region
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    result = system.apply_language(
        state, config_home=config_home)
    audit.record("region.set", region)
    primary = (state.get("languages") or ["en"])[0]
    return {"region": region,
            "preview": locales.example_formats(
                f"{primary}_{region}"),
            **result}


def set_keyboard(layouts, state=None, save=None,
                 config_home=None):
    cleaned = []
    for layout in layouts or []:
        code = str(layout).strip().lower()
        if not re.fullmatch(r"[a-z]{2,3}([_-][a-z0-9]+)?",
                            code):
            raise LocalizationError(
                f"invalid XKB layout code {layout!r}")
        if code not in cleaned:
            cleaned.append(code)
    if not cleaned:
        cleaned = ["us"]
    state = state or _cfg.load_state()
    state["keyboard_layouts"] = cleaned
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    result = system.apply_keyboard(cleaned,
                                   config_home=config_home)
    audit.record("keyboard.set", ",".join(cleaned))
    return {"layouts": cleaned, **result}


def set_timezone(name, state=None, save=None, runner=None):
    state = state or _cfg.load_state()
    return system.set_timezone(name, state=state,
                               save=save, runner=runner)


def set_input_method(im, state=None, save=None,
                     config_home=None):
    im = (im or "").strip().lower()
    if im not in ("", "ibus", "fcitx5"):
        raise LocalizationError(
            f"unsupported input method {im!r} (Dayo "
            f"supports none/ibus/fcitx5 env selection)")
    state = state or _cfg.load_state()
    state["input_method"] = im
    if save is None:
        _cfg.save_state(state)
    else:
        save(state)
    result = system.apply_language(
        state, config_home=config_home)
    audit.record("input_method.set", im or "(none)")
    return {"input_method": im or None, **result,
            "im_status": system.im_status()}


def _match_language(text):
    low = (text or "").lower()
    for code, (endonym, _d, _s, _r, _g) in \
            locales.LANGUAGES.items():
        names = {code, endonym.lower(),
                 locales.language_info(code)[
                     "english_name"].lower()}
        # "chinese" alone maps to zh (simplified default).
        for name in names:
            if re.search(rf"\b{re.escape(name)}\b", low):
                return code
    return None


def handle_intent(text, state=None, runner=None,
                  config_home=None):
    state = state or _cfg.load_state()
    low = (text or "").lower()

    if "language to" in low or "change" in low \
            and "language" in low:
        code = _match_language(text)
        if code:
            result = set_languages([code, "en"],
                                   state=state,
                                   config_home=config_home)
            return {"intent": "set_language",
                    "executed": result["applied"],
                    "language": code, **result}
        return {"intent": "set_language",
                "executed": False,
                "detail": "language not recognized — "
                          "supported: " + ", ".join(
                              sorted(locales.LANGUAGES))}

    if "keyboard" in low:
        code = _match_language(text)
        if code and code in LAYOUT_MAP:
            layout = LAYOUT_MAP[code]
            result = set_keyboard([layout], state=state,
                                  config_home=config_home)
            return {"intent": "set_keyboard",
                    "executed": result["applied"],
                    "layout": layout, **result}
        return {"intent": "set_keyboard",
                "executed": False,
                "detail": "could not map language to an "
                          "XKB layout"}

    if "24-hour" in low or "24 hour" in low:
        state["clock24"] = True
        _cfg.save_state(state)
        audit.record("clock.set", "24h")
        return {"intent": "clock24", "executed": True,
                "detail": "24-hour clock preferred "
                          "(per-user Dayo preference; "
                          "desktop clock module reads "
                          "locale — takes effect on "
                          "restart)"}
    if "12-hour" in low or "12 hour" in low:
        state["clock24"] = False
        _cfg.save_state(state)
        audit.record("clock.set", "12h")
        return {"intent": "clock12", "executed": True,
                "detail": "12-hour clock preferred"}

    tz_match = re.search(r"timezone to\s+([A-Za-z_/+-]+)",
                         text, re.IGNORECASE)
    if tz_match or "timezone" in low:
        wanted = (tz_match.group(1) if tz_match else "")
        zones = system.list_timezones()
        matches = [z for z in zones
                   if wanted and wanted.lower()
                   in z.lower()]
        exact = [z for z in zones if z.lower()
                 == wanted.lower()]
        chosen = (exact or matches or [None])[0]
        if len(matches) > 1 and not exact:
            return {"intent": "set_timezone",
                    "executed": False,
                    "detail": "ambiguous timezone — "
                              "candidates:",
                    "candidates": matches[:10]}
        if chosen:
            result = set_timezone(chosen, state=state,
                                  runner=runner)
            return {"intent": "set_timezone",
                    "executed": True, **result}
        return {"intent": "set_timezone",
                "executed": False,
                "detail": "timezone not found in IANA "
                          "database: " + (wanted or "?")}

    if "explain" in low:
        code = _match_language(text)
        lang_name = locales.language_info(
            code)["english_name"] if code else "English"
        return {"intent": "explain", "executed": False,
                **explain_with_ai(
                    "system message",
                    {"request": text},
                    language=lang_name)}

    if "status" in low or "language" in low:
        return {"intent": "status", "executed": False,
                "overview": overview(state)}

    return {"intent": "unknown", "executed": False,
            "detail": "supported: 'change my system "
                      "language to <language>', 'set my "
                      "keyboard to <language>', 'use a "
                      "24-hour clock', 'change my timezone "
                      "to <IANA zone>', 'explain this in "
                      "<language>'"}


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
                    "detail": "no Dayo AI provider enabled "
                              "— built-in status text is "
                              "used instead (model language "
                              "support varies)"}
        lang_note = (f" Respond in {language}."
                     if language else "")
        prompt = (
            f"Explain this Dayo OS localization {topic} "
            f"in simple language.{lang_note} Do not suggest "
            f"sending private text to external services:\n"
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
                "language": language or "model default",
                "note": "AI text only — no setting was "
                        "changed by this explanation."}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}
