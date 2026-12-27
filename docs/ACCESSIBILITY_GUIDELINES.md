# Accessibility Guidelines for Dayo Developers

Dayo apps are Qt 6 / KDE Plasma native apps: standard Qt
widgets already provide keyboard navigation, focus order,
screen-reader exposure (via the platform accessibility
bridge), scalable fonts, and high-contrast theme support.
Accessibility work is mostly *not breaking* that:

## Do

- **Use standard widgets** (QPushButton, QLineEdit,
  QTableWidget, dialogs) — they carry labels, mnemonics,
  and AT support for free.
- **Label every control** (`setWhatsThis` for hints,
  buddy labels for inputs) and keep tab order logical.
- **Keyboard shortcuts** for frequent actions
  (`QShortcut`/menu mnemonics); never mouse-only flows.
- **Don't encode meaning in color alone** — pair status
  color with text/icons (Dayo's own Health Center does:
  status word + detail text).
- **Respect scaling**: use layout managers, not absolute
  positions; test at 125%/150% display scaling.
- **High contrast**: rely on the Plasma color scheme
  (`dayo_sdk.settings.theme_info()` tells you which is
  active); avoid hard-coded foreground/background pairs.

## Avoid

- Custom-drawn buttons/inputs without accessibility roles.
- Text rendered only inside images (icons need text
  alternatives via accessible names).
- Blocking dialogs on startup paths; announce via status
  bar/notifications instead.

## Testing

- Keyboard-only walkthrough of your main window.
- Switch Plasma to a high-contrast scheme and re-check.
- Increase font scaling in Plasma settings and confirm
  nothing clips (layouts should reflow, not overflow).
