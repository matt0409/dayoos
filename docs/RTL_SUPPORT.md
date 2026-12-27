# RTL Support (Phase 24, §7)

## What is implemented

- Direction registry: Arabic (`ar`) and Hebrew (`he`)
  are RTL (`dayo_i18n.rtl.is_rtl`), also fa/ur recognised.
- The Language Center switches the Qt application layout
  direction (`RightToLeft`) when an RTL language is
  primary, and back for LTR — LTR layouts are unaffected.
- Directional icon mirroring table (`rtl.directional_icon`):
  forward/next/start/end flip (`go-next`↔`go-previous`,
  `arrow-right`↔`arrow-left`, `go-first`↔`go-last`);
  non-directional icons pass through unchanged.
- `bidi_wrap()` wraps maximal strong-direction runs in
  LRM/RLM marks for plain-text contexts (notifications,
  reports, audit views) mixing e.g. Latin and Arabic.
  Full UBA shaping/rendering remains the Qt/GTK text
  stack's job; Dayo never hand-rolls bidi reordering.
- Arabic catalog (`ar.po`, 60% computed) includes the six
  CLDR plural forms; Arabic-Indic digits and month names
  are in the regional formatter.
- Accessibility interplay (Phase 23): detected-language
  announcements and font scaling are language-aware in
  the Center/docs; no Phase 23 setting is reset by a
  language change.

## Developer guidance

Use start/end layout semantics, never hard-coded
left/right positioning or directional icons that imply
flow (see also `docs/LOCALIZATION_GUIDE.md`). Keep
numbers/dates as separate format calls so embedding them
in RTL sentences stays bidi-safe.

## Honest limits (NOT TESTED live)

Live widget mirroring in KDE apps, selection/keyboard
navigation order, mixed-direction dialogs, and icon
flipping inside Plasma/Calamares/SDDM were **not**
render-tested in Phase 24 (no display/KDE in the build
sandbox). The direction/icon/bidi *logic* is unit-tested;
a live KDE RTL session pass is required before claiming
full RTL desktop support.
