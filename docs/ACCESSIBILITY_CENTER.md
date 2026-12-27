# Dayo Accessibility Center

Native PyQt6 app (tabs mirror the categories):

- **Vision** — text/interface scale, high contrast, color
  inversion, color-vision correction, cursor size, focus
  ring (Dayo apps), reduced motion/transparency, dyslexia
  font; Undo button.
- **Hearing** — visual alerts (+duration/persistence/flash
  attempts), mono audio, balance, output volume; test alert.
- **Mobility** — Sticky/Slow/Bounce/Mouse keys, key-repeat
  delay, double-click interval, pointer speed.
- **Speech** — speak-text box, engine/voice listing,
  dictate button (confirmation + recording indicator).
- **Cognitive** — simplified notifications, spacing, focus
  mode, plain-language explanations.
- **Keyboard & OSK** — launch `dayo-osk`, injector status.
- **Screen Reader** — Orca/AT-SPI status, enable/disable.
- **Profiles** — switch (with confirmation gate), save
  current as profile, restore defaults.

Every control carries an accessible name; the Center
applies the recorded focus-ring width to itself. Applies
show per-setting results (method + verified), snapshot
for undo first, and never claim success without read-back.

```bash
dayo-access status     # same engine, CLI form
dayo-access doctor     # which tools are actually present
```
