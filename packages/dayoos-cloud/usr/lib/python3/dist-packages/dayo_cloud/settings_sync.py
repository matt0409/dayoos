"""Settings synchronization (Phase 21, §5).

Exports a *selected subset* (per-category toggles) of the
user's KDE settings into a versioned JSON bundle stored
through the sync provider. Import is preview-first:
`preview()` diffs local vs remote bundle with revision
numbers; `apply()` only runs on explicit confirmation and
never silently overwrites — a bundle whose revision is
ahead on both sides is a conflict the user resolves.
Local previous configuration is backed up before apply
(under data_home/settings-backups/).
"""

import configparser
import json
import shutil
import time
from pathlib import Path

from . import audit, config as _cfg
from .providers import ProviderError

BUNDLE_PATH = ".dayo/settings-bundle.json"
CATEGORIES = ("kde_globals", "wallpaper", "fonts")


def _kdeglobals(config_home=None):
    base = Path(config_home) if config_home else \
        Path.home() / ".config"
    return base / "kdeglobals"


def collect_local(categories, config_home=None):
    bundle = {"version": 1,
              "created": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                       time.gmtime()),
              "rev": 0, "categories": {}}
    cfg_home = Path(config_home) if config_home else \
        Path.home() / ".config"
    if "kde_globals" in categories:
        parser = configparser.RawConfigParser()
        parser.optionxform = str
        path = cfg_home / "kdeglobals"
        sections = {}
        if path.is_file():
            try:
                with path.open(encoding="utf-8",
                               errors="ignore") as fh:
                    parser.read_file(fh)
                for section in parser.sections():
                    sections[section] = dict(
                        parser.items(section))
            except (configparser.Error, OSError):
                sections = {}
        bundle["categories"]["kde_globals"] = sections
    if "wallpaper" in categories:
        # Plasma wallpaper lives in appletsrc; record the
        # referenced image path if discoverable.
        applets = cfg_home / "plasma-org.kde.plasma.desktop-appletsrc"
        wallpaper = None
        if applets.is_file():
            text = applets.read_text(errors="ignore")
            for line in text.splitlines():
                if "Image=" in line and line.strip() \
                        .startswith("Image"):
                    wallpaper = line.split("=", 1)[1].strip()
        bundle["categories"]["wallpaper"] = {
            "image": wallpaper}
    if "fonts" in categories:
        fonts_path = cfg_home / "kdeglobals"
        parser = configparser.RawConfigParser()
        parser.optionxform = str
        fonts = {}
        if fonts_path.is_file():
            try:
                with fonts_path.open(encoding="utf-8",
                                     errors="ignore") as fh:
                    parser.read_file(fh)
                if parser.has_section("General"):
                    for key in ("font", "menuFont",
                                "smallestReadableFont"):
                        if parser.has_option("General", key):
                            fonts[key] = parser.get(
                                "General", key)
            except (configparser.Error, OSError):
                pass
        bundle["categories"]["fonts"] = fonts
    state = _load_rev_state()
    bundle["rev"] = state.get("local_rev", 0) + 1
    return bundle


def _rev_path():
    return _cfg.data_home() / "settings-rev.json"


def _load_rev_state():
    path = _rev_path()
    if path.is_file():
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            pass
    return {"local_rev": 0, "applied_remote_rev": 0}


def _save_rev_state(state):
    path = _rev_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(state, indent=2) + "\n")


def export_bundle(provider, categories, config_home=None):
    bundle = collect_local(categories, config_home)
    provider.write(BUNDLE_PATH,
                   json.dumps(bundle, indent=2).encode())
    state = _load_rev_state()
    state["local_rev"] = bundle["rev"]
    _save_rev_state(state)
    audit.record("settings.export",
                 f"rev {bundle['rev']}",
                 categories=list(bundle["categories"]))
    return {"exported": True, "rev": bundle["rev"],
            "categories": list(bundle["categories"])}


def fetch_remote(provider):
    try:
        raw = provider.read(BUNDLE_PATH)
    except ProviderError:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def preview(provider, config_home=None):
    """Diff local vs remote without changing anything."""
    remote = fetch_remote(provider)
    state = _load_rev_state()
    local_rev = state.get("local_rev", 0)
    if remote is None:
        return {"remote_exists": False,
                "local_rev": local_rev,
                "conflict": False,
                "detail": "no remote settings bundle — "
                          "export creates one"}
    remote_rev = remote.get("rev", 0)
    local_now = collect_local(
        list(remote.get("categories", {}).keys()),
        config_home)
    changes = []
    for category, remote_parsed in \
            (remote.get("categories") or {}).items():
        if local_now["categories"].get(category) \
                != remote_parsed:
            changes.append(category)
    conflict = remote_rev > local_rev and bool(changes) \
        and state.get("applied_remote_rev", 0) < remote_rev \
        and local_rev > state.get("applied_remote_rev", 0)
    return {
        "remote_exists": True,
        "local_rev": local_rev,
        "remote_rev": remote_rev,
        "changed_categories": changes,
        "conflict": bool(conflict),
        "detail": ("both sides moved since last sync — "
                   "review before applying"
                   if conflict else
                   ("remote is newer — preview shows "
                    "categories that would change"
                    if remote_rev > local_rev else
                    "no remote changes to apply")),
        "remote": remote,
    }


def backup_current_local(config_home=None):
    cfg_home = Path(config_home) if config_home else \
        Path.home() / ".config"
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    dest = _cfg.data_home() / "settings-backups" / stamp
    dest.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("kdeglobals",
                 "plasma-org.kde.plasma.desktop-appletsrc"):
        src = cfg_home / name
        if src.is_file():
            shutil.copy2(src, dest / name)
    return dest


def apply_remote(provider, *, confirm=False,
                 config_home=None):
    """Apply the remote bundle (confirmed only). Writes
    kde_globals/fonts back into kdeglobals via a backup-
    first merge of the synced keys; wallpaper is reported
    (path recorded — copying image files is the sync
    engine's job, not settings')."""
    if not confirm:
        raise ValueError("applying remote settings "
                         "requires explicit confirmation")
    remote = fetch_remote(provider)
    if remote is None:
        return {"applied": False,
                "reason": "no remote bundle"}
    backup_dir = backup_current_local(config_home)
    cfg_home = Path(config_home) if config_home else \
        Path.home() / ".config"
    applied = []
    categories = remote.get("categories") or {}
    path = cfg_home / "kdeglobals"
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    if path.is_file():
        try:
            with path.open(encoding="utf-8",
                           errors="ignore") as fh:
                parser.read_file(fh)
        except configparser.Error:
            parser = configparser.RawConfigParser()
            parser.optionxform = str
    for category in ("kde_globals", "fonts"):
        sections = categories.get(category)
        if not sections:
            continue
        if category == "fonts":
            sections = {"General": sections}
        for section, items in sections.items():
            if not parser.has_section(section):
                parser.add_section(section)
            for key, value in (items or {}).items():
                parser.set(section, key, str(value))
        applied.append(category)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        parser.write(fh)
    if "wallpaper" in categories:
        applied.append("wallpaper-recorded")
    state = _load_rev_state()
    state["applied_remote_rev"] = remote.get("rev", 0)
    state["local_rev"] = remote.get("rev", 0)
    _save_rev_state(state)
    audit.record("settings.apply",
                 f"rev {remote.get('rev')}",
                 backup=str(backup_dir))
    return {"applied": True, "rev": remote.get("rev"),
            "categories_applied": applied,
            "local_backup": str(backup_dir),
            "detail": "previous kdeglobals backed up "
                      "before apply; restart Plasma "
                      "components to see changes"}
