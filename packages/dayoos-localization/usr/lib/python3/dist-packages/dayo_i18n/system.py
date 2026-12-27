"""System locale/timezone/keyboard application (Phase 24).

Per-user, real mechanisms:
- `~/.config/plasma-workspace/env/10-dayo-locale.sh`
  exporting LANGUAGE (priority chain), LANG, LC_TIME,
  LC_NUMERIC, LC_MONETARY, and input-method modules.
  KDE/Plasma sources these at login; Qt apps read them
  directly. Takes effect at next login (documented).
- `kdeglobals [Translations] Language=` priority chain.
- `kwinrc [Xkb] Layout=` keyboard layouts.
- Timezone via `timedatectl set-timezone` when the
  system bus answers; the preference is always persisted
  and the detected zone read from /etc/localtime.

KDE INI writes use the same verified-direct-merge
approach as Phase 23 (configparser), keeping this
package independent while honouring the same files.
"""

import configparser
import os
import shutil
import subprocess
from pathlib import Path

from . import audit, locales
from .config import config_home as _dayo_config_home

try:
    import zoneinfo as _zoneinfo
except Exception:  # noqa: BLE001
    _zoneinfo = None


class SystemLocaleError(Exception):
    pass


def _kde_dir(config_home=None):
    if config_home:
        return Path(config_home)
    return Path.home() / ".config"


def _read_ini(path):
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    if Path(path).is_file():
        with open(path, encoding="utf-8",
                  errors="ignore") as fh:
            parser.read_file(fh)
    return parser


def write_kde_value(filename, group, key, value,
                    config_home=None):
    path = _kde_dir(config_home) / filename
    parser = _read_ini(path)
    if not parser.has_section(group):
        parser.add_section(group)
    if value is None:
        if parser.has_option(group, key):
            parser.remove_option(group, key)
    else:
        parser.set(group, key, str(value))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        parser.write(fh)
    check = _read_ini(path)
    observed = check.get(group, key) \
        if check.has_option(group, key) else None
    return {"applied": observed == (str(value)
                                    if value is not None
                                    else None),
            "file": filename, "group": group, "key": key,
            "value": observed}


# ------------------------------------------------------------------ #
# Timezone

def list_timezones():
    if _zoneinfo is not None:
        try:
            zones = sorted(_zoneinfo.available_timezones())
            if zones:
                return zones
        except Exception:  # noqa: BLE001
            pass
    root = Path("/usr/share/zoneinfo")
    zones = []
    if root.is_dir():
        for path in root.rglob("*"):
            if path.is_file():
                rel = str(path.relative_to(root))
                if not rel.startswith(("posix/", "right/",
                                       "Etc/Unknown")):
                    zones.append(rel)
    return sorted(zones)


def detected_timezone():
    link = Path("/etc/localtime")
    try:
        if link.is_symlink():
            target = str(link.resolve())
            marker = "/zoneinfo/"
            if marker in target:
                return target.split(marker, 1)[1]
    except OSError:
        pass
    tool = shutil.which("timedatectl")
    if tool:
        try:
            proc = subprocess.run(
                [tool, "show", "-p", "Timezone",
                 "--value"], capture_output=True, text=True,
                timeout=10)
            zone = proc.stdout.strip()
            if zone and proc.returncode == 0:
                return zone
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def set_timezone(name, state=None, save=None,
                 runner=None):
    zones = list_timezones()
    if name not in zones:
        raise SystemLocaleError(
            f"unknown timezone {name!r} (IANA database)")
    applied = False
    detail = "preference saved; system bus unavailable " \
             "in this environment"
    run = runner
    tool = shutil.which("timedatectl")
    if run is None and tool:
        def run(argv):  # noqa: PLC0415
            proc = subprocess.run(argv, capture_output=True,
                                  text=True, timeout=20)
            return proc.returncode, proc.stdout, proc.stderr
    if run is not None:
        argv = [(tool or "timedatectl"), "set-timezone", name]
        try:
            rc, _o, err = run(argv)
            if rc == 0:
                applied = True
                detail = "timezone set via timedatectl"
            else:
                detail = ("timedatectl refused: "
                          f"{(err or rc)!s}"[:160]
                          + " (preference still saved)")
        except Exception as exc:  # noqa: BLE001
            detail = f"timedatectl failed: {exc} " \
                     f"(preference still saved)"
    if state is not None:
        state["timezone"] = name
        if save is None:
            from . import config as _cfg  # noqa: PLC0415
            _cfg.save_state(state)
        else:
            save(state)
    audit.record("timezone.set", name, applied=applied)
    return {"timezone": name, "applied": applied,
            "detected_now": detected_timezone(),
            "detail": detail}


# ------------------------------------------------------------------ #
# Language chain + region env apply

def _locale_tag(lang, region):
    lang_base = str(lang).split("_")[0].split("-")[0]
    resolved, _data = locales.resolve_locale(
        f"{lang_base}_{region}" if region else lang_base)
    return resolved


def build_env_script(state):
    languages = state.get("languages") or ["en"]
    region = state.get("region") or "US"
    primary = _locale_tag(languages[0], region)
    chain = ":".join(
        _locale_tag(lang, region) if lang == languages[0]
        else str(lang).replace("-", "_")
        for lang in languages)
    lines = [
        "# Generated by Dayo Language Center — do not edit "
        "by hand (regenerated on language change).",
        f"export LANGUAGE={chain}",
        f"export LANG={primary}.UTF-8",
    ]
    time_locale = primary
    lines.append(f"export LC_TIME={time_locale}.UTF-8")
    lines.append(
        f"export LC_NUMERIC={primary}.UTF-8")
    lines.append(
        f"export LC_MONETARY={primary}.UTF-8")
    im = state.get("input_method") or ""
    if im in ("ibus", "fcitx5"):
        lines.append(f"export GTK_IM_MODULE={im}")
        lines.append(f"export QT_IM_MODULE={im}")
        lines.append(f"export XMODIFIERS=@im={im}")
    return "\n".join(lines) + "\n"


def apply_language(state, config_home=None, save=None):
    """Write env script + KDE Translations priority."""
    kde_dir = _kde_dir(config_home)
    env_dir = kde_dir / "plasma-workspace" / "env"
    env_dir.mkdir(parents=True, exist_ok=True)
    script = env_dir / "10-dayo-locale.sh"
    content = build_env_script(state)
    script.write_text(content)
    script.chmod(0o755)
    verified_env = script.is_file() and \
        script.read_text() == content
    chain = ":".join(
        str(lang).replace("-", "_")
        for lang in (state.get("languages") or ["en"]))
    kde_result = write_kde_value(
        "kdeglobals", "Translations", "Language", chain,
        config_home=config_home)
    region = state.get("region") or "US"
    locale_chain = ":".join(
        _locale_tag(lang, region)
        for lang in (state.get("languages") or ["en"]))
    write_kde_value(
        "kdeglobals", "Translations", "Languages",
        locale_chain, config_home=config_home)
    audit.record("language.apply", chain,
                 env_verified=verified_env)
    return {
        "env_script": str(script),
        "env_verified": bool(verified_env),
        "kde_translations": kde_result,
        "applied": bool(verified_env
                        and kde_result["applied"]),
        "detail": "takes effect at next login (Plasma "
                  "env) and for KDE apps via Translations "
                  "priority; running apps keep their "
                  "current language until restarted",
    }


def apply_keyboard(layouts, config_home=None):
    joined = ",".join(layouts or ["us"])
    result = write_kde_value("kwinrc", "Xkb", "Layout",
                             joined, config_home=config_home)
    audit.record("keyboard.apply", joined)
    result["detail"] = "KWin XKB layout(s) recorded; " \
                       "switch via your configured shortcut"
    return result


def current_kde_layouts(config_home=None):
    parser = _read_ini(_kde_dir(config_home) / "kwinrc")
    if parser.has_option("Xkb", "Layout"):
        return parser.get("Xkb", "Layout").split(",")
    return []


def im_status():
    return {
        "ibus": {"present": bool(shutil.which("ibus")),
                 "path": shutil.which("ibus")},
        "fcitx5": {"present": bool(shutil.which("fcitx5")),
                   "path": shutil.which("fcitx5")},
        "env": {name: os.environ.get(name)
                for name in ("GTK_IM_MODULE",
                             "QT_IM_MODULE", "XMODIFIERS",
                             "LANG", "LANGUAGE")},
        "detail": "input methods integrate via the "
                  "plasma env vars when you select one; "
                  "install via App Center (ibus/fcitx5 "
                  "packages) — Dayo bundles no IME",
    }


def current_env_locale():
    return {
        "LANG": os.environ.get("LANG"),
        "LANGUAGE": os.environ.get("LANGUAGE"),
        "LC_TIME": os.environ.get("LC_TIME"),
        "timezone_detected": detected_timezone(),
    }
