# Dayo Accessibility Overview

Phase 23 makes Dayo OS's accessibility real and native:
settings that write actual KDE configuration (verified by
read-back), a screen-reader toggle wired to Orca/AT-SPI,
local text-to-speech and dictation, hearing and motor
levers through the real audio/input stacks, an on-screen
keyboard, undoable applies, and validated profiles.

**Defaults reproduce a stock desktop.** Nothing starts
automatically: Orca starts from your button press, the
microphone opens only on your explicit dictation action,
and no speech model loads until you ask.

## Honest scope

The build sandbox for Phase 23 had no KDE session, Orca,
speech engines, or audio tools (verified). Everything
here is therefore proven at the layer that can be proven
without them — settings files, command construction,
pipelines against fake runners/stub binaries — and
labelled accordingly:

- IMPLEMENTED AND TESTED: settings apply/verify/undo,
  profiles + validated import, TTS argv + voice
  install/remove (file://), STT pipeline + recording
  deletion, hearing argv, OSK injection plans, intents, CLI.
- IMPLEMENTED BUT NOT FULLY TESTED: Center/OSK GUIs
  (compiled, never rendered), Orca enable/autostart
  (stub-binary tested), AccessX keys + pointer settings
  (written to KDE files; Wayland honouring varies),
  high-contrast apply (tool absent here; detection-tested).
- PARTIALLY IMPLEMENTED: focus ring (Dayo apps only),
  wallpaper luminance (PPM/PGM only), screen flash,
  automatic captions (manual dictation pipeline only),
  interface scale (Qt apps, next login).
- NOT IMPLEMENTED: predictive text on the OSK (by design),
  OSK at the login screen (display-manager dependent),
  SDDM/Calamares theme changes.

No claim of full accessibility compliance is made —
settings existing is not compliance. See
`ACCESSIBILITY_TESTING.md` for the per-surface audit,
including what still needs a real desktop to verify.

## Components

- `dayoos-accessibility` (`dayo_access`): settings,
  kdeconfig, profiles, screenreader, speech, dictation,
  hearing, osk, widgets, engine.
- `dayo-access` CLI, Dayo Accessibility Center GUI,
  `dayo-osk` on-screen keyboard.
- Reuses Phase 17 (read-only AI explain), Phase 19/21/22
  (notify/audit/credential conventions).
