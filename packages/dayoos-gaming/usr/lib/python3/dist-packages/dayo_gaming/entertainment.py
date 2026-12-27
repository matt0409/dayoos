"""Entertainment center backend for Dayo Gaming (Phase 18).

Real installed media players (VLC, mpv, Kodi), real local
media libraries (user folders scanned on request — nothing
scans silently), `ffprobe` metadata when available, user
playlists (JSON), and default-app associations via `xdg-mime`.
No media is bundled and no streaming sources are provided;
third-party services (Jellyfin etc.) are user installations
this center can point at, never embedded.
"""

import json
import mimetypes
import re
import shutil
import subprocess
from pathlib import Path

from . import config as _cfg

_PLAYERS = (
    ("vlc", "VLC media player", "video/music"),
    ("mpv", "mpv", "video/music"),
    ("kodi", "Kodi", "media center"),
    ("jellyfin", "Jellyfin (client/server install)", "media server"),
    ("plex", "Plex", "media server"),
)

_VIDEO_EXTS = {".mkv", ".mp4", ".avi", ".mov", ".webm", ".m4v",
               ".ts", ".wmv", ".flv", ".mpg", ".mpeg"}
_AUDIO_EXTS = {".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a",
               ".aac", ".wma"}
_MEDIA_EXTS = _VIDEO_EXTS | _AUDIO_EXTS


class EntertainmentError(Exception):
    pass


def player_statuses():
    out = []
    for binary_name, label, role in _PLAYERS:
        binary = shutil.which(binary_name)
        out.append({
            "id": binary_name, "name": label, "role": role,
            "available": binary is not None,
            "binary": binary or "",
            "detail": (f"{label} found ({binary})" if binary else
                       f"{label} not installed — install via the "
                       f"App Center (schemes vary by source)."),
        })
    return out


def _default_player(preference="vlc"):
    for status in player_statuses():
        if status["id"] == preference and status["available"]:
            return status
    for status in player_statuses():
        if status["available"] and status["role"] in (
                "video/music",):
            return status
    return None


def parse_ffprobe_json(text):
    try:
        data = json.loads(text or "{}")
    except Exception:  # noqa: BLE001
        return {}
    fmt = data.get("format") or {}
    result = {}
    if fmt.get("duration"):
        try:
            result["duration_s"] = round(float(fmt["duration"]))
        except (TypeError, ValueError):
            pass
    if fmt.get("bit_rate"):
        result["bit_rate"] = fmt["bit_rate"]
    codecs = []
    for stream in data.get("streams") or []:
        if stream.get("codec_type") in ("video", "audio"):
            codecs.append(f"{stream['codec_type']}:"
                          f"{stream.get('codec_name', '?')}")
    if codecs:
        result["codecs"] = codecs
    return result


def probe_media(path, runner=None):
    binary = shutil.which("ffprobe")
    if not binary:
        return {}
    run = runner or subprocess.run
    try:
        proc = run([binary, "-v", "quiet", "-print_format", "json",
                    "-show_format", "-show_streams", str(path)],
                   capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return {}
    if proc.returncode != 0:
        return {}
    return parse_ffprobe_json(proc.stdout)


def scan_media(folders=None, probe=False, runner=None, max_files=2000):
    """Scan user media folders (explicit roots only)."""
    roots = folders if folders is not None else \
        ( _cfg.load_config().get("media_folders") or [])
    items = []
    scanned = []
    for root in roots:
        base = Path(root)
        if not base.is_dir():
            continue
        scanned.append(str(base))
        for path in base.rglob("*"):
            if len(items) >= max_files:
                break
            if not path.is_file() or path.suffix.lower() not in \
                    _MEDIA_EXTS:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            kind = "video" if path.suffix.lower() in _VIDEO_EXTS \
                else "audio"
            item = {"path": str(path), "name": path.name,
                    "kind": kind, "size_bytes": size,
                    "mime": mimetypes.guess_type(path.name)[0] or ""}
            if probe:
                item["metadata"] = probe_media(path, runner=runner)
            items.append(item)
    items.sort(key=lambda i: (i["kind"], i["name"].lower()))
    return {
        "folders": scanned,
        "items": items,
        "count": len(items),
        "truncated": len(items) >= max_files,
        "detail": (f"{len(items)} media file(s) in "
                   f"{len(scanned)} folder(s)" if scanned else
                   "no media folders configured/found"),
    }


def _playlists_path():
    return _cfg.data_home() / "playlists.json"


def list_playlists():
    try:
        data = json.loads(_playlists_path().read_text())
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def save_playlist(name, paths):
    if not name:
        raise EntertainmentError("playlist name is required")
    paths = [str(Path(p)) for p in paths]
    playlists = list_playlists()
    playlists[name] = paths
    _playlists_path().parent.mkdir(parents=True, exist_ok=True)
    _playlists_path().write_text(json.dumps(playlists, indent=2)
                                  + "\n")
    return {"name": name, "count": len(paths)}


def delete_playlist(name):
    playlists = list_playlists()
    if name not in playlists:
        return False
    del playlists[name]
    _playlists_path().write_text(json.dumps(playlists, indent=2)
                                  + "\n")
    return True


def associations(runner=None):
    """Default video/audio apps via xdg-mime (real query)."""
    binary = shutil.which("xdg-mime")
    if not binary:
        return {"available": False, "detail":
                "xdg-mime not found (package: xdg-utils)"}
    run = runner or subprocess.run
    result = {}
    for mime in ("video/mp4", "video/x-matroska", "audio/mpeg"):
        try:
            proc = run([binary, "query", "default", mime],
                       capture_output=True, text=True, timeout=15)
            result[mime] = (proc.stdout or "").strip()
        except (OSError, subprocess.SubprocessError):
            result[mime] = ""
    return {"available": True, "defaults": result,
            "detail": "current defaults from xdg-mime"}


def launch_media(paths, player="vlc", launcher=None):
    """Launch media with a detected player (argv, no shell)."""
    if isinstance(paths, (str, Path)):
        paths = [paths]
    if not paths:
        raise EntertainmentError("no media paths given")
    status = _default_player(player)
    if status is None:
        raise EntertainmentError(
            "no media player installed (looked for vlc/mpv) — "
            "install one via the App Center.")
    argv = [status["binary"]] + [str(p) for p in paths]
    run = launcher or (lambda a: subprocess.Popen(
        a, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True))
    run(argv)
    return {"launched": True, "player": status["name"],
            "argv": argv}
