# Accessibility Testing — evidence and gaps

Automated layer (this repo, **43 tests, all passing** at
Phase 23): temp-KDE-dir file applies with read-back,
idempotent text scaling, profile validation/import
rejection, undo snapshots, Orca stub-binary
enable/autostart/disable, TTS argv for all three engines,
voice install/remove (file://, manifest-scoped), whisper
argv + full dictate pipeline (recording deleted,
transcript absent from audit), pactl argv math, OSK
injection plans (ydotool/wtype/clipboard-honest), layout
loading, intent flows, CLI exit codes (rc3 gates).

## Manual / hardware tests still required (NOT TESTED)

Checklist for a real Plasma session (record results here
when done; do not mark passed without running):

- [ ] Keyboard-only navigation of Center + OSK + each
      Dayo app (focus order visible, no traps)
- [ ] Orca announcements: focus changes, window switches,
      notifications, form errors in Dayo apps
- [ ] Text scale 2.0: no clipped controls in Center/OSK
- [ ] High-contrast LAF renders Center/OSK readably
- [ ] KWin: color inversion, colorblind correction,
      AnimationSpeed=0, blur-off actually take effect
- [ ] Sticky/Slow/Bounce/Mouse keys behaviour (Wayland)
- [ ] Espeak/Piper audibly speak (rate/pitch/volume),
      offline with installed voice
- [ ] Dictation with real mic + whisper model; insertion
      into a text field via ydotool/wtype
- [ ] Mono/balance/volume audibly correct via pactl
- [ ] OSK typing into a real focused window (Wayland/X11)
- [ ] Login screen (SDDM) keyboard/screen-reader state:
      theme-dependent, currently NOT SUPPORTED by Dayo
- [ ] Calamares installer at large text scale / keyboard
      only (installer theme untouched in v1)
- [ ] Performance with Orca + TTS active (subjective +
      `top` snapshot; no artificial benchmark claimed)

## Per-surface audit (§13)

| Surface | State |
|---|---|
| Dayo Accessibility Center / OSK | accessible names + focus ring; keyboard pass pending manual test |
| Other Dayo app GUIs | pre-Phase-23; names inconsistent — audit per app (developer guide now exists) |
| Login (SDDM) | no Dayo a11y theme change in v1 — depends on SDDM virtual-keyboard support |
| Installer (Calamares) | untouched in v1; large-text/keyboard pass pending |
| Notifications | visual alerts + simplified mode implemented for Dayo notifications |
| Error dialogs | plain-language + named confirmations in Dayo apps (pattern) |

Performance: no background service runs; Orca/TTS/STT are
on-demand processes; dictation models load only during
dictation. Graceful degradation everywhere (absent tool →
honest status, never a crash).
