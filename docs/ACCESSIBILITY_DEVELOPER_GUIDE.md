# Accessibility Developer Guide (Dayo OS native apps)

Standards: **WCAG 2.2** (target AA for Dayo UI text),
**AT-SPI2** for native accessibility trees, Qt/GTK native
accessibility APIs. WAI-ARIA applies to web content only —
do **not** sprinkle ARIA onto native Qt widgets (it does
nothing there; use the platform bridges).

## Rules for Dayo native apps

1. **Every interactive widget gets an accessible name**
   (and description when purpose isn't obvious from the
   label): `dayo_access.widgets.annotate(w, "Name", "Desc")`.
   Containers/tabs/outputs too.
2. **Full keyboard operability**: logical focus order
   (tab chain = visual order), visible focus (use
   `widgets.apply_focus_ring` — Dayo apps must call it),
   keyboard shortcuts for primary actions, Esc/Enter
   conventions, no keyboard traps.
3. **Semantic controls**: buttons are buttons, sliders
   are sliders — custom-drawn clickable labels break
   AT-SPI and switch devices. Progress/status via real
   status text, not color alone.
4. **Contrast**: text ≥ 4.5:1 (AA normal), large text/UI
   ≥ 3:1. Test with `widgets.min_contrast_pair_is_readable`.
   Status is never conveyed by color alone (add text/icon).
5. **Scaling**: layouts must survive 200% text scale and
   QT_SCALE_FACTOR ≥ 2 without clipped controls (use
   layout managers, wrapping, scroll areas).
6. **Motion**: honour reduced-motion settings — no
   essential information in animation; provide instant
   alternatives.
7. **Errors**: plain language, say what happened + what
   to do; confirm destructive/high-risk actions by name.
8. **Speech/mic**: never start capture without an explicit
   user action + visible indicator; never log transcripts.

## Reusable helpers

`dayo_access.widgets`: `annotate`, `accessible_button`,
`apply_focus_ring`, `min_contrast_pair_is_readable`.
New Dayo GUIs should use them and set accessible names on
every control (Phase 23 Center/OSK do).

## Testing checklist (per app)

Keyboard-only pass (Tab/Shift-Tab/Enter/Esc/arrows),
focus visible at all times, screen reader pass (Orca on
AT-SPI-instrumented build), 200% text scale pass,
high-contrast theme pass, reduced-motion pass. Record
results in `ACCESSIBILITY_TESTING.md` format — "untested"
is an acceptable entry; "passed" without evidence is not.
