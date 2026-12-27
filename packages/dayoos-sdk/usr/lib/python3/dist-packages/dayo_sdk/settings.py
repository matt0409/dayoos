"""Dayo Settings API (Phase 20) — read-only in SDK 1.0.

Reads the KDE Plasma user settings that live in
~/.config/kdeglobals (theme, color scheme, fonts) using a
raw INI parse. Writes are intentionally **not** offered:
setting changes belong to the native KDE/Plasma settings
stack (KConfig) and the desktop's own panels; an SDK write
path that fights the running session would be worse than
none. Documented in DAYO_SYSTEM_API.md.
"""

import configparser
from pathlib import Path


def _kdeglobals(config_home=None):
    base = Path(config_home) if config_home else \
        Path.home() / ".config"
    path = base / "kdeglobals"
    parser = configparser.RawConfigParser()
    parser.optionxform = str  # keep case (Key=Value style)
    try:
        with path.open(encoding="utf-8", errors="ignore") as fh:
            parser.read_file(fh)
    except (configparser.Error, OSError):
        return None, path
    return parser, path


def _get(parser, section, key):
    if parser is None or not parser.has_option(section, key):
        return None
    return parser.get(section, key)


def theme_info(config_home=None):
    parser, path = _kdeglobals(config_home)
    return {
        "exists": parser is not None,
        "path": str(path),
        "color_scheme": _get(parser, "Colors:Window",
                             "ColorScheme"),
        "look_and_feel": _get(parser, "KDE", "LookAndFeelPackage"),
        "font": _get(parser, "General", "font"),
        "detail": ("kdeglobals read" if parser is not None
                   else "no readable kdeglobals (not a KDE "
                        "session or first login pending)"),
    }


def read_key(section, key, config_home=None):
    parser, _path = _kdeglobals(config_home)
    return _get(parser, section, key)


def personalization():
    theme = theme_info()
    return {"theme": theme,
            "detail": theme["detail"]}
