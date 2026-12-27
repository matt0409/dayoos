"""Installed-game library discovery for Dayo Gaming (Phase 18).

Only *real* sources are used — no hardcoded or invented game
entries:

- Steam libraries: ``libraryfolders.vdf`` + ``appmanifest_*.acf``
  files under every detected Steam root.
- Desktop launchers: ``.desktop`` entries whose Exec launches
  Steam (``steam://``), Lutris, Heroic or Bottles.
- User-added custom entries (JSON store in the data home).

Custom entries are stored verbatim; launches always use argv
lists (never a shell).
"""

import json
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from . import config as _cfg
from . import runtimes as _runtimes


class LibraryError(Exception):
    pass


# ------------------------------------------------------------------ #
# VDF (Valve KeyValues) minimal parser

_TOKEN_RE = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')


def parse_vdf(text):
    """Parse Valve KeyValues text into nested dicts/lists."""
    tokens = []
    for match in _TOKEN_RE.finditer(text or ""):
        if match.group(1) is not None:
            tokens.append(match.group(1).replace('\\"', '"')
                          .replace("\\\\", "\\"))
        else:
            tokens.append(match.group(2))
    pos = 0

    def parse_block():
        nonlocal pos
        node = {}
        while pos < len(tokens):
            tok = tokens[pos]
            if tok == "}":
                pos += 1
                return node
            if tok == "{":
                pos += 1
                continue
            key = tok
            pos += 1
            if pos < len(tokens) and tokens[pos] == "{":
                pos += 1
                node[key] = parse_block()
            elif pos < len(tokens):
                node[key] = tokens[pos]
                pos += 1
            else:
                node[key] = ""
        return node

    return parse_block()


def _vdf_library_paths(vdf_text):
    doc = parse_vdf(vdf_text)
    folders = doc.get("libraryfolders") or {}
    paths = []
    if isinstance(folders, dict):
        for key, value in folders.items():
            if isinstance(value, dict) and value.get("path"):
                paths.append(value["path"])
            elif key != "contentstatsid" and isinstance(value, str) \
                    and value.startswith("/"):
                paths.append(value)  # very old format fallback
    return paths


def parse_appmanifest(text):
    doc = parse_vdf(text)
    app = doc.get("AppState") or {}
    if not isinstance(app, dict) or not app.get("appid"):
        return None
    try:
        size = int(app.get("SizeOnDisk") or 0)
    except (TypeError, ValueError):
        size = 0
    return {
        "appid": str(app["appid"]),
        "name": app.get("name") or f"Steam app {app['appid']}",
        "installdir": app.get("installdir", ""),
        "size_bytes": size,
        "state_flags": app.get("StateFlags", ""),
        "fully_installed": app.get("StateFlags") == "4",
    }


def steam_library(roots=None):
    """All installed Steam games across detected libraries."""
    games = []
    for root in (roots if roots is not None
                 else _runtimes.steam_roots()):
        root = Path(root)
        library_dirs = [root]
        vdf = root / "config" / "libraryfolders.vdf"
        if vdf.is_file():
            try:
                for extra in _vdf_library_paths(
                        vdf.read_text(errors="ignore")):
                    p = Path(extra)
                    if p.is_dir() and p != root:
                        library_dirs.append(p)
            except OSError:
                pass
        for lib in library_dirs:
            apps_dir = lib / "steamapps"
            if not apps_dir.is_dir():
                continue
            for manifest in sorted(apps_dir.glob("appmanifest_*.acf")):
                try:
                    info = parse_appmanifest(
                        manifest.read_text(errors="ignore"))
                except OSError:
                    continue
                if not info:
                    continue
                game_dir = apps_dir / "common" / info["installdir"]
                games.append({
                    **info,
                    "source": "steam",
                    "library": str(lib),
                    "path": str(game_dir) if info["installdir"]
                    else "",
                    "exists": game_dir.is_dir(),
                    "launch_argv": ["steam",
                                    f"steam://rungameid/{info['appid']}"],
                })
    games.sort(key=lambda g: g["name"].lower())
    return games


# ------------------------------------------------------------------ #
# Desktop launcher discovery

_LAUNCHER_HINTS = (
    ("steam://", "steam"),
    ("steam ", "steam"),
    ("lutris", "lutris"),
    ("heroic", "heroic"),
    ("bottles", "bottles"),
)


def _desktop_entries(dirs):
    entries = []
    for base in dirs:
        base = Path(base)
        if not base.is_dir():
            continue
        for desktop in sorted(base.glob("*.desktop")):
            try:
                text = desktop.read_text(errors="ignore")
            except OSError:
                continue
            fields = {}
            for line in text.splitlines():
                if "=" in line and not line.startswith((";", "[")):
                    key, _, value = line.partition("=")
                    fields.setdefault(key.strip(), value.strip())
            exec_line = fields.get("Exec", "")
            if not exec_line or \
                    fields.get("Type", "Application") != "Application":
                continue
            if fields.get("NoDisplay", "").lower() == "true":
                continue
            source = None
            low = exec_line.lower()
            for hint, src in _LAUNCHER_HINTS:
                if hint in low:
                    source = src
                    break
            if source is None:
                continue
            try:
                argv = shlex.split(exec_line)
            except ValueError:
                continue
            argv = [tok for tok in argv
                    if tok not in ("%u", "%U", "%f", "%F")]
            entries.append({
                "id": desktop.stem,
                "name": fields.get("Name") or desktop.stem,
                "source": source,
                "desktop_file": str(desktop),
                "launch_argv": argv,
                "size_bytes": 0,
                "path": "",
                "exists": True,
            })
    return entries


def desktop_library(dirs=None):
    if dirs is None:
        dirs = [Path("/usr/share/applications"),
                Path.home() / ".local" / "share" / "applications"]
    return _desktop_entries(dirs)


# ------------------------------------------------------------------ #
# Custom user entries + launch history (data-home JSON)

def _custom_path():
    return _cfg.data_home() / "custom-games.json"


def _history_path():
    return _cfg.data_home() / "launch-history.jsonl"


def list_custom_entries():
    try:
        data = json.loads(_custom_path().read_text())
        if isinstance(data, list):
            return data
    except Exception:  # noqa: BLE001
        pass
    return []


def add_custom_entry(name, argv):
    if not name or not isinstance(argv, list) or not argv or \
            not all(isinstance(t, str) and t for t in argv):
        raise LibraryError(
            "custom entry needs a name and a non-empty argv list")
    entries = list_custom_entries()
    entry = {"name": name, "source": "custom",
             "launch_argv": argv, "size_bytes": 0, "path": "",
             "exists": True, "custom": True}
    entries.append(entry)
    _custom_path().parent.mkdir(parents=True, exist_ok=True)
    _custom_path().write_text(json.dumps(entries, indent=2) + "\n")
    return entry


def remove_custom_entry(name):
    entries = list_custom_entries()
    kept = [e for e in entries if e.get("name") != name]
    if len(kept) == len(entries):
        return False
    _custom_path().write_text(json.dumps(kept, indent=2) + "\n")
    return True


def record_launch(game_name, source, argv):
    _history_path().parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    line = json.dumps({"ts": stamp, "name": game_name,
                       "source": source, "argv": list(argv)}) + "\n"
    with _history_path().open("a") as fh:
        fh.write(line)


def launch_history(limit=50):
    path = _history_path()
    if not path.is_file():
        return []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
    return list(reversed(out))


# ------------------------------------------------------------------ #

def full_library(extra_roots=(), desktop_dirs=None):
    """Merged real library: Steam + desktop launchers + custom."""
    games = steam_library(
        list(_runtimes.steam_roots(extra_roots))
        if not extra_roots else
        [Path(p) for p in extra_roots])
    seen_names = {g["name"].lower() for g in games}
    for entry in desktop_library(desktop_dirs):
        key = entry["name"].lower()
        if entry["source"] == "steam" and key in seen_names:
            continue  # steam manifest already covers it
        games.append(entry)
    for entry in list_custom_entries():
        entry.setdefault("id", f"custom:{entry['name']}")
        games.append(entry)
    total = sum(g.get("size_bytes") or 0 for g in games)
    return {
        "games": games,
        "count": len(games),
        "total_size_bytes": total,
        "by_source": _count_by(games, "source"),
    }


def _count_by(games, key):
    out = {}
    for game in games:
        src = game.get(key, "unknown")
        out[src] = out.get(src, 0) + 1
    return out


def launch(game, launcher=None):
    """Launch a library entry by argv (no shell). Records history."""
    argv = game.get("launch_argv") or []
    if not argv:
        raise LibraryError(f"{game.get('name', 'game')}: no "
                           f"launch command recorded")
    binary = argv[0]
    if "/" not in binary and shutil.which(binary) is None:
        raise LibraryError(
            f"{binary} was not found — install the launcher "
            f"first (see Runtimes tab).")
    run = launcher or (lambda a: subprocess.Popen(
        a, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True))
    run(list(argv))
    record_launch(game.get("name", "?"), game.get("source", "?"),
                  argv)
    return {"launched": True, "argv": list(argv),
            "name": game.get("name", "?")}
