# Phase 23 Audit — Accessibility & Inclusive Experience

Date: 2026-12-27. Branch: session branch (new PR vs merged
main `cfae65c`).

## §1 findings

- Base: Debian 13 trixie, KDE Plasma 6, SDDM, Qt 6/PyQt6
  Dayo apps, Calamares installer (`dayoos-live` etc/calamares
  incl. keyboard.conf), XDG config/data conventions,
  per-phase `dayoos-*` packages in both ISO lists.
- **Zero accessibility code exists** in any package
  (grep-verified). No Orca/AT-SPI integration, no TTS/STT
  wiring (Phase 17 detects whisper.cpp/Piper for AI voice
  *features* but exposes no a11y settings), no OSK.
- Reusable: Phase 21 kdeglobals read/merge pattern
  (settings_sync), Phase 9 device/audio detection, Phase 17
  Assistant (read-only explain), Phase 19 notify (throttle
  concepts), Phase 21/22 credential + audit policies.

## Sandbox capability (evidence limits)

Absent (verified `command -v`): kwriteconfig6/kreadconfig6,
orca, espeak-ng/espeak, spd-say, piper, whisper binaries,
onboard, wtype/ydotool/xdotool, pactl/pw-record/parec/
ffmpeg, fc-list/fc-match, gsettings, qdbus, xset, PIL.
Consequence (house pattern): settings are applied through
real KDE config files (`kdeglobals`, `kwinrc`, `kaccessrc`)
preferring `kwriteconfig6` when present, with read-back
verification; speech/input/audio tools are invoked via
real subprocess argv when present. Tests inject fake
runners and temp config homes to prove construction,
persistence and verification. Live Plasma/Orca/hardware
behaviour = NOT TESTED.

## KDE mechanisms relied on (documented, version-dependent)

- Fonts/text: `kdeglobals [General]` font entries (pt size).
- Global Qt scale: `~/.config/plasma-workspace/env/*.sh`
  exporting `QT_SCALE_FACTOR` (login-scoped, real).
- Cursor: `kdeglobals [Mouse] cursorSize/cursorTheme`.
- Double-click: `kdeglobals [KDE] DoubleClickInterval`.
- KWin effects: `kwinrc [Plugins] <effect>Enabled`
  (invert, blur, colorblindness), `[Compositing]
  AnimationSpeed`, `[Keyboard] RepeatDelay/Rate`.
- AccessX keys: `kaccessrc [Keyboard]` (legacy X11 path;
  Wayland behaviour varies — labelled PARTIAL).
- Pointer: `kwinrc [Libinput]` pointer settings (PARTIAL).
- High contrast: detected look-and-feel/color-scheme names
  under /usr/share, applied via plasma-apply-* tools when
  present else mirrored kdeglobals keys with verification.
- Orca autostart: XDG `~/.config/autostart/*.desktop`.
- SDDM login OSK: display-manager virtual-keyboard support
  is theme-dependent → NOT SUPPORTED by Dayo v1 (documented).

## Decisions

- New package `dayoos-accessibility` (`dayo_access`),
  `dayo-access` CLI, Dayo Accessibility Center GUI,
  `dayo-osk` on-screen keyboard. All defaults = platform
  defaults; nothing starts automatically (Orca/OSK only on
  explicit user action; undo snapshots for every apply).
- TTS engines detected in order piper/espeak-ng/speech-
  dispatcher; piper voice install from user URL into a
  Dayo-managed dir only (manifest-scoped removal).
- STT: whisper.cpp/python-whisper when present; mic never
  opens silently; recordings deleted unless user opts to
  keep; transcripts never audit-logged.
- Profiles validate imports strictly (known keys/types/
  ranges); unknown keys rejected.
- Classification preview: IMPLEMENTED+TESTED (fake runners):
  settings model/apply/verify/undo, profiles, TTS argv,
  STT argv+privacy, OSK plans, hearing pactl argv, intents,
  CLI; PARTIAL: AccessX keys, pointer, focus ring (Dayo
  apps), wallpaper luminance (PPM/PGM only), captions
  (manual STT pipeline only); NOT TESTED: live Plasma,
  Orca announcements, SDDM/installer a11y, real hardware.
