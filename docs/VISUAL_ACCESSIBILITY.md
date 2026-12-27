# Visual Accessibility

All settings persist (relag/relogin-safe mechanisms) and
every apply is read-back verified; the Center can preview
by applying (undo snapshot first) — there is no separate
mock preview, because the result *is* the real setting.

| Feature | Mechanism | Scope |
|---|---|---|
| Text size | `kdeglobals [General]` font pt sizes (base captured once; idempotent) | apps restart/relogin for some |
| Interface scale | `QT_SCALE_FACTOR` via `~/.config/plasma-workspace/env/` | Qt apps, next login |
| High contrast | detected look-and-feel via `plasma-apply-lookandfeel` (else mirrored kdeglobals key) | needs a contrast package present |
| Color inversion | KWin invert effect (`kwinrc [Plugins] kwininvertEnabled`) | KWin sessions |
| Color-vision correction | KWin colorblindness effect + correction type | PARTIAL, Plasma-version dependent |
| Reduced transparency | KWin blur effect off | the supported lever |
| Reduced motion | KWin `AnimationSpeed=0` | KWin sessions |
| Cursor size/theme | `kdeglobals [Mouse] cursorSize/cursorTheme` | KDE apps |
| Focus indicators | width recorded; Dayo apps' stylesheet | Dayo apps only (no KDE global key) |
| Dyslexia-friendly font | family rewrite when a matching font is detected on system | needs font installed |
| Wallpaper contrast help | PPM/PGM luminance → advisory recommendation | PPM/PGM only (no stdlib JPEG/PNG) |

```bash
dayo-access set text_scale 1.5
dayo-access set interface_scale 1.25
dayo-access set cursor_size 48
dayo-access set high_contrast true     # needs contrast LAF package
dayo-access undo                       # roll back last apply
```

Per-app support varies: Qt/KDE apps honour fonts, cursor,
and scale; GTK apps honour fonts/cursor via their own
stacks; some apps ignore individual settings. Nothing
here claims universal honoring.

Testing status: file-level applies + detection logic are
tested (temp KDE dirs, fake share roots, PPM fixtures).
Live visual verification on Plasma: **NOT TESTED**.
