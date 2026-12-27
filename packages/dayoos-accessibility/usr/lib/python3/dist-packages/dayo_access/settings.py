"""Accessibility settings schema and KDE apply layer (§3, §8).

Each setting maps to a real KDE config file/key (see
kdeconfig.py) or a real mechanism (plasma-workspace env
script for Qt scale). Applies are read-back verified.
Settings whose KDE target is version-dependent
(AccessX keys, pointer profile, colorblind correction
type) are still written + verified at the file level but
labelled PARTIAL in docs: whether a given Plasma build
honours them on Wayland varies, and that truth is
reported in each result's detail rather than hidden.
"""

import configparser
import json
import re
import shutil
import subprocess
from pathlib import Path

from . import config as _cfg
from . import kdeconfig

# key -> (kind, default, bounds/options)
DEFS = {
    "text_scale": ("float", 1.0, (0.75, 2.0)),
    "interface_scale": ("float", 1.0, (0.75, 2.0)),
    "high_contrast": ("bool", False, None),
    "cursor_size": ("int", 24, (12, 96)),
    "cursor_theme": ("str", "Breeze_Light", None),
    "color_inversion": ("bool", False, None),
    "colorblind": ("choice", "",
                   ("", "protanopia", "deuteranopia",
                    "tritanopia")),
    "reduced_motion": ("bool", False, None),
    "reduced_transparency": ("bool", False, None),
    "focus_ring_width": ("int", 2, (1, 6)),
    "dyslexia_font": ("bool", False, None),
    "sticky_keys": ("bool", False, None),
    "slow_keys": ("bool", False, None),
    "bounce_keys": ("bool", False, None),
    "mouse_keys": ("bool", False, None),
    "key_repeat_delay": ("int", None, (100, 3000)),
    "key_repeat_rate": ("int", None, (1, 100)),
    "double_click_ms": ("int", 400, (100, 2000)),
    "pointer_speed": ("float", None, (-1.0, 1.0)),
    "pointer_accel": ("choice", "adaptive",
                      ("adaptive", "flat")),
}

SCHEMA_DEFAULTS = {key: spec[1] for key, spec in DEFS.items()}

FONT_KEYS = ("font", "menuFont", "smallestReadableFont",
             "toolBarFont", "taskbarFont")
FONT_BASE_DEFAULTS = {"font": 10.0, "menuFont": 10.0,
                      "smallestReadableFont": 8.0,
                      "toolBarFont": 10.0,
                      "taskbarFont": 10.0}


class SettingError(ValueError):
    pass


def validate_value(key, value):
    if key not in DEFS:
        raise SettingError(f"unknown setting {key!r}")
    kind, _default, bounds = DEFS[key]
    if kind == "bool":
        if not isinstance(value, bool):
            raise SettingError(f"{key} must be true/false")
    elif kind == "int":
        if value is None:
            return None
        if isinstance(value, bool) \
                or not isinstance(value, int):
            raise SettingError(f"{key} must be an integer")
        if bounds and not (bounds[0] <= value <= bounds[1]):
            raise SettingError(
                f"{key}={value} outside {bounds}")
    elif kind == "float":
        if value is None:
            return None
        if isinstance(value, bool) \
                or not isinstance(value, (int, float)):
            raise SettingError(f"{key} must be a number")
        value = float(value)
        if bounds and not (bounds[0] <= value <= bounds[1]):
            raise SettingError(
                f"{key}={value} outside {bounds}")
    elif kind == "choice":
        if value not in bounds:
            raise SettingError(
                f"{key}={value!r} not in {bounds}")
    elif kind == "str":
        if not isinstance(value, str) \
                or not value.strip() or len(value) > 80:
            raise SettingError(f"{key} must be a short "
                               f"non-empty string")
        value = value.strip()
    return value


def validate_dict(raw, partial=True):
    """Validate an imported settings dict. Returns
    (clean, errors); unknown keys are errors (§11)."""
    if not isinstance(raw, dict):
        return {}, ["top level must be a settings object"]
    clean, errors = {}, []
    for key, value in raw.items():
        if key not in DEFS:
            errors.append(f"unknown setting {key!r}")
            continue
        try:
            clean[key] = validate_value(key, value)
        except SettingError as exc:
            errors.append(str(exc))
    if not partial:
        for key in DEFS:
            clean.setdefault(key, SCHEMA_DEFAULTS[key])
    return clean, errors


# ------------------------------------------------------------------ #
# Font handling (text_scale + dyslexia font)

def _font_base_path():
    return _cfg.data_home() / "font-base.json"


def _parse_font_size(font_string):
    parts = (font_string or "").split(",")
    if len(parts) >= 2:
        try:
            return float(parts[1])
        except ValueError:
            return None
    return None


def _rewrite_font(font_string, size, family=None):
    parts = (font_string or "").split(",")
    if family:
        if parts:
            parts[0] = family
        else:
            parts = [family]
    if len(parts) >= 2:
        parts[1] = str(int(round(size))) \
            if float(size).is_integer() else str(size)
    elif len(parts) == 1 and parts[0]:
        parts.append(str(int(round(size))))
    return ",".join(parts)


def _apply_font_scale(scale, family, config_home, runner):
    """Rewrite [General] fonts to base*scale (+family).

    Base sizes are captured once (first apply) so repeated
    applies are idempotent rather than compounding."""
    path_file = "kdeglobals"
    bases = {}
    base_path = _font_base_path()
    if base_path.is_file():
        try:
            bases = json.loads(base_path.read_text())
        except (OSError, ValueError):
            bases = {}
    first_time = not bases
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    kde_dir = Path(config_home) if config_home \
        else Path.home() / ".config"
    kde_path = kde_dir / path_file
    # config_home here is the KDE config dir itself.
    if kde_path.is_file():
        with kde_path.open(encoding="utf-8",
                           errors="ignore") as fh:
            parser.read_file(fh)
    results = {}
    new_bases = dict(bases)
    general = {}
    if parser.has_section("General"):
        general = dict(parser.items("General"))
    for key in FONT_KEYS:
        current = general.get(key)
        if current is None and key not in FONT_BASE_DEFAULTS:
            continue
        if key in bases:
            base_size = bases[key]
        elif first_time and current:
            parsed = _parse_font_size(current)
            base_size = parsed if parsed else \
                FONT_BASE_DEFAULTS.get(key, 10.0)
            new_bases[key] = base_size
        else:
            base_size = bases.get(
                key, FONT_BASE_DEFAULTS.get(key, 10.0))
        template = current or f"Sans,{base_size}"
        new_value = _rewrite_font(template,
                                  base_size * scale, family)
        results[key] = kdeconfig.write_value(
            path_file, "General", key, new_value,
            config_home=config_home, runner=runner)
    if new_bases:
        base_path.parent.mkdir(parents=True, exist_ok=True,
                               mode=0o700)
        base_path.write_text(json.dumps(new_bases))
    ok = results and all(r["applied"]
                         for r in results.values())
    return {"applied": bool(ok),
            "method": "kdeglobals-fonts",
            "verified": bool(ok and all(
                r["verified"] for r in results.values())),
            "keys": results,
            "detail": f"font sizes set to base × {scale}"
                      + (f", family {family}" if family
                         else "")}


def _find_dyslexia_family(fonts_roots=None):
    roots = fonts_roots or [Path("/usr/share/fonts"),
                            Path.home() / ".fonts",
                            Path.home() / ".local/share/fonts"]
    for root in roots:
        if not Path(root).is_dir():
            continue
        for path in Path(root).rglob("*"):
            name = path.name.lower()
            if "opendyslexic" in name:
                return "OpenDyslexic"
            if "comicsans" in name.replace(" ", ""):
                return "Comic Sans MS"
    if shutil.which("fc-match"):
        try:
            proc = subprocess.run(
                ["fc-match", "OpenDyslexic"],
                capture_output=True, text=True, timeout=10)
            out = proc.stdout.strip()
            if out and "not found" not in out.lower() \
                    and "fallback" not in out.lower():
                return "OpenDyslexic"
        except (OSError, subprocess.SubprocessError):
            pass
    return None


# ------------------------------------------------------------------ #
# High contrast detection

def _find_contrast_lookfeel(share_roots=None):
    roots = share_roots or [Path("/usr/share/plasma/look-and-feel")]
    for root in roots:
        if not Path(root).is_dir():
            continue
        for entry in sorted(Path(root).iterdir()):
            if entry.is_dir() and "contrast" in \
                    entry.name.lower():
                return entry.name
    return None


def _apply_high_contrast(enabled, config_home, runner,
                         share_roots=None):
    LAF_KEY = "LookAndFeelPackage"
    if enabled:
        candidate = _find_contrast_lookfeel(share_roots)
        if not candidate:
            return {"applied": False, "method": "none",
                    "verified": False,
                    "detail": "no high-contrast look-and-feel "
                              "package detected under "
                              "/usr/share/plasma/look-and-feel "
                              "— install one via App Center "
                              "(breeze high-contrast) then "
                              "retry"}
        if shutil.which("plasma-apply-lookandfeel") \
                or runner is not None:
            argv = ["plasma-apply-lookandfeel", candidate]
            run = runner
            if run is None:
                def run(a, timeout=30):  # noqa: PLC0415
                    proc = subprocess.run(
                        a, capture_output=True, text=True,
                        timeout=timeout)
                    return proc.returncode, proc.stdout, \
                        proc.stderr
            try:
                rc, _o, err = run(argv)
                if rc != 0:
                    return {"applied": False,
                            "method": "plasma-apply-lookandfeel",
                            "verified": False,
                            "detail": f"look-and-feel apply "
                                      f"failed: {(err or rc)!s}"[:250]}
                # Mirror verification through kdeglobals.
                observed = kdeconfig.read_value(
                    "kdeglobals", "KDE", LAF_KEY, config_home)
                return {"applied": True,
                        "method": "plasma-apply-lookandfeel",
                        "verified": observed == candidate,
                        "detail": f"look-and-feel {candidate} "
                                  f"applied via tool"
                                  + ("" if observed == candidate
                                     else " (kdeglobals "
                                     "read-back differs — the "
                                     "tool is authoritative)")}
            except Exception as exc:  # noqa: BLE001
                return {"applied": False, "method": "tool",
                        "verified": False,
                        "detail": f"tool failed: {exc}"}
        result = kdeconfig.write_value(
            "kdeglobals", "KDE", LAF_KEY, candidate,
            config_home=config_home, runner=runner)
        result["detail"] = (
            "high-contrast look-and-feel recorded in "
            "kdeglobals (plasma-apply-lookandfeel not "
            "present; applies on next login/restart)")
        return result
    result = kdeconfig.write_value(
        "kdeglobals", "KDE", LAF_KEY, None,
        config_home=config_home, runner=runner)
    result["detail"] = "look-and-feel override removed " \
        "(system default restored)"
    return result


# ------------------------------------------------------------------ #
# Per-setting apply

def _env_script_apply(scale, config_home):
    kde_dir = Path(config_home or _cfg.config_home())
    env_dir = kde_dir / "plasma-workspace" / "env"
    target = env_dir / "10-dayo-access-scale.sh"
    if float(scale) == 1.0:
        if target.is_file():
            target.unlink()
        return {"applied": True, "method": "env-script",
                "verified": not target.exists(),
                "detail": "Qt scale override removed "
                          "(1.0 = platform default)"}
    env_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f"export QT_SCALE_FACTOR={scale}\n")
    verified = target.is_file() and \
        f"QT_SCALE_FACTOR={scale}" in target.read_text()
    return {"applied": True, "method": "env-script",
            "verified": verified,
            "detail": "QT_SCALE_FACTOR set for Qt apps; "
                      "takes effect at next login"}


def apply_setting(key, value, config_home=None, runner=None,
                  share_roots=None, fonts_roots=None):
    value = validate_value(key, value)
    ch = config_home
    w = lambda f, g, k, v: kdeconfig.write_value(  # noqa: E731
        f, g, k, v, config_home=ch, runner=runner)
    if key == "text_scale":
        return _apply_font_scale(float(value), None, ch,
                                 runner)
    if key == "interface_scale":
        return _env_script_apply(float(value), ch)
    if key == "high_contrast":
        return _apply_high_contrast(bool(value), ch, runner,
                                    share_roots)
    if key == "cursor_size":
        return w("kdeglobals", "Mouse", "cursorSize", value)
    if key == "cursor_theme":
        return w("kdeglobals", "Mouse", "cursorTheme", value)
    if key == "color_inversion":
        return w("kwinrc", "Plugins", "kwininvertEnabled",
                 "true" if value else "false")
    if key == "colorblind":
        enabled = "true" if value else "false"
        result = w("kwinrc", "Plugins",
                   "kwin_colorblindnessEnabled", enabled)
        if value:
            type_result = w(
                "kwinrc", "Effect-ColorBlindnessCorrection",
                "CorrectionType", value)
            result["correction_type"] = type_result
        result["detail"] = (
            "KWin colorblindness effect toggled; correction "
            "type recorded (Plasma-version dependent — "
            "verify in System Settings → Accessibility)")
        return result
    if key == "reduced_motion":
        return w("kwinrc", "Compositing", "AnimationSpeed",
                 0 if value else 2)
    if key == "reduced_transparency":
        return w("kwinrc", "Plugins", "kwin_blurEnabled",
                 "false" if value else "true")
    if key == "focus_ring_width":
        return {"applied": True,
                "method": "dayo-apps-stylesheet",
                "verified": True,
                "detail": "recorded; Dayo apps apply this "
                          "focus-ring width via stylesheet "
                          "(no system-wide KDE focus-width "
                          "key exists)"}
    if key == "dyslexia_font":
        if not value:
            return {"applied": True,
                    "method": "kdeglobals-fonts",
                    "verified": True,
                    "detail": "dyslexia font preference "
                              "off (family left as-is)"}
        family = _find_dyslexia_family(fonts_roots)
        if not family:
            return {"applied": False, "method": "none",
                    "verified": False,
                    "detail": "no dyslexia-friendly font "
                              "detected on this system — "
                              "install one (e.g. "
                              "OpenDyslexic) via App Center, "
                              "then retry"}
        return _apply_font_scale(1.0, family, ch, runner)
    if key in ("sticky_keys", "slow_keys", "bounce_keys",
               "mouse_keys"):
        kmap = {"sticky_keys": "StickyKeys",
                "slow_keys": "SlowKeys",
                "bounce_keys": "BounceKeys",
                "mouse_keys": "MouseKeys"}
        result = w("kaccessrc", "Keyboard", kmap[key],
                   "true" if value else "false")
        result["detail"] = (
            "AccessX key recorded in kaccessrc; honoured "
            "by X11/XWayland sessions and some Wayland "
            "setups — PARTIAL, verify in your session")
        return result
    if key == "key_repeat_delay":
        if value is None:
            return {"applied": True, "method": "skipped",
                    "verified": True,
                    "detail": "unset (platform default)"}
        return w("kwinrc", "Keyboard", "RepeatDelay", value)
    if key == "key_repeat_rate":
        if value is None:
            return {"applied": True, "method": "skipped",
                    "verified": True,
                    "detail": "unset (platform default)"}
        return w("kwinrc", "Keyboard", "RepeatRate", value)
    if key == "double_click_ms":
        return w("kdeglobals", "KDE", "DoubleClickInterval",
                 value)
    if key == "pointer_speed":
        if value is None:
            return {"applied": True, "method": "skipped",
                    "verified": True,
                    "detail": "unset (platform default)"}
        result = w("kwinrc", "Libinput", "PointerSpeed",
                   f"{float(value):.2f}")
        result["detail"] = (
            "pointer speed recorded in kwinrc [Libinput] "
            "(PARTIAL — per-device overrides may take "
            "precedence)")
        return result
    if key == "pointer_accel":
        profile = {"flat": "0", "adaptive": "1"}[value]
        result = w("kwinrc", "Libinput", "AccelProfile",
                   profile)
        result["detail"] = (
            "pointer acceleration profile recorded "
            "(PARTIAL — see pointer_speed note)")
        return result
    raise SettingError(f"unhandled setting {key!r}")  # noqa: B904


def apply_all(settings, config_home=None, runner=None,
              share_roots=None, fonts_roots=None):
    results = {}
    for key, value in (settings or {}).items():
        try:
            results[key] = apply_setting(
                key, value, config_home=config_home,
                runner=runner, share_roots=share_roots,
                fonts_roots=fonts_roots)
        except SettingError as exc:
            results[key] = {"applied": False,
                            "method": "none",
                            "verified": False,
                            "detail": str(exc)}
    applied = sum(1 for r in results.values()
                  if r.get("applied"))
    return {"results": results, "applied_count": applied,
            "failed": [k for k, r in results.items()
                       if not r.get("applied")]}


# ------------------------------------------------------------------ #
# Wallpaper luminance (PPM/PGM only — stdlib has no JPEG/PNG codec)

def wallpaper_luminance(path):
    """Average relative luminance 0..1 for PPM/PGM files,
    or None for unsupported formats/errors."""
    try:
        with open(path, "rb") as fh:
            magic = fh.readline().strip()
            if magic not in (b"P6", b"P5", b"P3", b"P2"):
                return None
            line = fh.readline()
            while line.startswith(b"#"):
                line = fh.readline()
            width, height = (int(x) for x in line.split()[:2])
            maxval = int(fh.readline().strip())
            channels = 3 if magic in (b"P6", b"P3") else 1
            count = width * height * channels
            if magic in (b"P6", b"P5"):
                data = fh.read(count)
                if len(data) < count:
                    return None
                step = 1 if maxval < 256 else 2
                values = data[::step][:count] \
                    if step == 1 else [
                        data[i] for i in range(
                            0, min(len(data), count * 2), 2)]
                samples = [v / maxval for v in values]
            else:
                text = fh.read().decode(errors="ignore")
                samples = [int(t) / maxval
                           for t in text.split()[:count]]
            if not samples or len(samples) % channels:
                return None
            total = 0.0
            for i in range(0, len(samples), channels):
                if channels == 3:
                    r, g, b = samples[i:i + 3]
                    total += 0.2126 * r + 0.7152 * g \
                        + 0.0722 * b
                else:
                    total += samples[i]
            return round(total / (len(samples) / channels), 4)
    except (OSError, ValueError, IndexError):
        return None


def wallpaper_advice(path):
    lum = wallpaper_luminance(path)
    if lum is None:
        return {"luminance": None,
                "detail": "unsupported image format here "
                          "(only PPM/PGM can be measured "
                          "without an image library); no "
                          "change made"}
    if lum < 0.35:
        rec = "dark wallpaper — dark widget/panel themes " \
              "will read best"
    elif lum > 0.65:
        rec = "bright wallpaper — light widget/panel " \
              "themes will read best"
    else:
        rec = "mid-tone wallpaper — either theme works; " \
              "high contrast helps most"
    return {"luminance": lum, "recommendation": rec,
            "detail": "advisory only; Dayo changes no "
                      "wallpaper/theme automatically"}
