# Entertainment Center (Dayo Gaming)

The Entertainment tab (and `dayo-gaming entertainment`)
covers local media playback with **real installed players**:

## Players

Detected: VLC, mpv, Kodi (media center), Jellyfin/Plex
(user-installed servers/clients — Dayo bundles none of
them). Install via the App Center (your sources) — e.g.
`vlc`, `mpv` are in the Debian archive.

Dayo Gaming launches your files with the chosen player via
argv (no shell). Playback itself is the player's job.

## Local media library

"Scan media folders" walks your configured folders
(default: `~/Videos`, `~/Music`, `~/Pictures`; configurable)
**on request only** — nothing scans in the background.
Results show kind (video/audio), size, and ffprobe
metadata (duration/codecs/bitrate) when `ffmpeg`'s ffprobe
is installed; otherwise filename/size only, honestly.

## Playlists & associations

- Playlists are simple JSON lists of paths
  (`dayo-gaming` CLI/API) — no exotic format claims.
- Default apps come from `xdg-mime query` (video/audio) so
  you see what double-clicking will use; changing defaults
  stays in your desktop's settings.

## Subtitles, audio devices, metadata

Handled by your player (VLC/mpv subtitle tracks, PipeWire
audio device selection in Settings → Audio). The center
points you there rather than duplicating player features.

## Streaming apps

Jellyfin/Plex/Steam Remote Play are *your* installations
and accounts. Dayo Gaming detects and reports them (see
GAME-STREAMING.md); it provides no media and no sources.
