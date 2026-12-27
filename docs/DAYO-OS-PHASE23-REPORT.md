# Dayo OS Phase 23 Report — Accessibility & Inclusive Experience

**Overall Dayo OS remains NOT READY** (C1 no ISO/boot/install
evidence, C2 GUIs never rendered, H1–H3 unchanged).
PR [#15](https://github.com/matt0409/dayoos/pull/15)
(commit `8d24d66`, 48 files, +5470/−5). Regression:
**527/527** (484 prior + 43 new). No tag, no release.
No full accessibility-compliance claim is made anywhere in
this phase.

## §20 completion report

1. **Features implemented** — verified KDE settings apply
   with undo (text/interface scale, cursor, high contrast,
   inversion/color-vision, reduced motion/transparency,
   AccessX keys, repeat/double-click/pointer); Orca
   management; local TTS (3 engines) + managed voices;
   local whisper dictation pipeline; hearing levers
   (visual alerts, pactl mono/balance/volume); on-screen
   keyboard; profiles with strict import; cognitive
   notification simplifications; confirmation-gated AI
   intents; Accessibility Center GUI + `dayo-access` CLI.
2. **Files created** — `dayo_access` (13 modules), 3
   executables, desktop entries/icons, en keyboard layout,
   debian packaging, in-package doc pointer, 43 tests,
   audit + 12 portal docs + this report.
3. **Files modified** — README, CHANGELOG,
   KNOWN-LIMITATIONS, both ISO lists, `build.sh` regex,
   both SBOMs, Phase 16 count test (121→122 / 120→121).
   No previous phase code changed.
4. **Native technologies integrated** — KDE config stack
   (kdeglobals/kwinrc/kaccessrc via kwriteconfig6-or-
   verified-direct-write), plasma-workspace env scripts,
   plasma-apply-lookandfeel, XDG autostart, Orca/AT-SPI2
   detection, Piper/eSpeak-NG/Speech Dispatcher argv APIs,
   whisper.cpp/whisper argv, PipeWire/PulseAudio pactl,
   ydotool/wtype/xdotool/wl-copy injectors, notify-send.
5. **Screen reader test results** — stub-binary tested:
   absent→honest status; enable launches with autostart
   entry written; disable kills + removes entry. Live
   Orca announcements: **NOT TESTED** (no Orca/KDE here).
6. **Speech engine test results** — argv for all 3 engines
   (clamps, piper length-scale, spd offsets, stdin mode)
   + fake-runner say() + file:// voice install/remove
   cycle. Audible speech: **NOT TESTED** (no engine/audio).
7. **Keyboard/input test results** — OSK plans (ydotool
   priority, wtype fallback, clipboard-labelled fallback,
   layout loading) + AccessX/repeat/pointer file writes
   verified. Real key behaviour in Plasma: **NOT TESTED**.
8. **Accessibility audit results** — per-surface table in
   `ACCESSIBILITY_TESTING.md`: Dayo GUIs annotated going
   forward (Center/OSK done); other Dayo apps predate the
   standard (developer guide now defines it); SDDM login
   and Calamares installer surfaces untouched in v1.
9. **Performance impact** — none at idle: no daemon, no
   autostart by default; engines/models load only on
   demand (dictation/TTS/Orca are explicit user actions).
   No benchmark is claimed (none could be run honestly).
10. **ISO integration results** — package in both lists,
    build.sh regex, SBOMs regenerated (trixie 122 /
    resolute 121), Phase 16 test passes; ships code-only
    (no user settings, recordings, or voices). ISO
    build/boot NOT TESTED (no Docker/QEMU here).
11. **Known limitations** — PARTIAL: AccessX keys and
    pointer (Wayland honouring varies), high contrast
    (needs contrast LAF present), interface scale (Qt/
    next-login), focus ring (Dayo apps), wallpaper
    luminance (PPM/PGM only), screen flash (rarely
    available), captions (manual dictation only).
12. **Not implemented** — OSK predictive text (deliberate
    privacy decision), login-screen OSK + installer theme
    a11y (display-manager dependent), dwell-click/switch
    scanning (no honest KDE backend in v1), per-device mic
    picker (system default only), automatic live captions.
13. **Git** — branch `arena/3488905e-dayoos`; PR #15 OPEN
    vs main, head `8d24d66` (verified); no force-push, no
    release; secret/transcript sweeps clean.

## Classification

| Feature | Label |
|---|---|
| Settings apply/verify/undo (fonts, cursor, kwinrc effects, env scale, double-click) | IMPLEMENTED AND TESTED |
| Profiles + validated import/export | IMPLEMENTED AND TESTED |
| TTS argv + managed voices | IMPLEMENTED AND TESTED (fake runner/file://) |
| Dictation pipeline + recording deletion | IMPLEMENTED AND TESTED (fake runner) |
| Hearing pactl argv + visual alerts | IMPLEMENTED AND TESTED (fake runner) |
| OSK backend plans + layouts | IMPLEMENTED AND TESTED |
| AI intents | IMPLEMENTED AND TESTED |
| Accessibility Center + OSK GUIs | IMPLEMENTED BUT NOT FULLY TESTED (compiled, never rendered) |
| Orca enable/autostart/disable | IMPLEMENTED BUT NOT FULLY TESTED (stub binary) |
| High-contrast apply | IMPLEMENTED BUT NOT FULLY TESTED (detection-tested; tool absent) |
| AccessX keys / pointer speed+accel | PARTIALLY IMPLEMENTED |
| Focus ring | PARTIALLY IMPLEMENTED (Dayo apps) |
| Wallpaper contrast assistance | PARTIALLY IMPLEMENTED (PPM/PGM) |
| Automatic captions / screen flash | NOT IMPLEMENTED / PARTIALLY (flash detection only) |
| Predictive text, login-screen OSK, installer a11y themes | NOT IMPLEMENTED |
| Live Plasma/Orca/hardware verification, ISO boot | BLOCKED (environment absent: no KDE/tools/hardware/Docker) |
