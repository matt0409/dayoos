# Motor Accessibility

Settings write real KDE files with read-back verification
(`kdeglobals`, `kwinrc`, `kaccessrc`). Honest scope per
setting — Plasma's Wayland input stack honours some of
these differently than X11 did, and results say PARTIAL
where that applies:

| Setting | Target | Scope |
|---|---|---|
| Sticky Keys | `kaccessrc [Keyboard] StickyKeys` | PARTIAL (X11/XWayland + some Wayland setups) |
| Slow Keys | `kaccessrc [Keyboard] SlowKeys` | PARTIAL (same) |
| Bounce Keys | `kaccessrc [Keyboard] BounceKeys` | PARTIAL (same) |
| Mouse Keys | `kaccessrc [Keyboard] MouseKeys` | PARTIAL (same) |
| Key repeat delay/rate | `kwinrc [Keyboard] RepeatDelay/RepeatRate` | KWin-read |
| Double-click interval | `kdeglobals [KDE] DoubleClickInterval` | KDE-global, reliable |
| Pointer speed / acceleration | `kwinrc [Libinput] PointerSpeed/AccelProfile` | PARTIAL (per-device overrides win) |
| On-screen keyboard | `dayo-osk` | IMPLEMENTED (injector-dependent) |

```bash
dayo-access set sticky_keys true
dayo-access set double_click_ms 700
dayo-access set pointer_speed 0.3
```

Not implemented: dwell-click automation and switch-device
scanning (no supported KDE backend to drive honestly in
v1); custom global shortcuts beyond KDE's own KCM (use
System Settings → Shortcuts). Touch-friendly sizing is
covered by interface scale + OSK scale settings.

## Testing status

File writes + verification tested against temp KDE dirs.
Actual key behaviour in a live Plasma session: **NOT
TESTED** (no KDE/X/Wayland in sandbox) — checklist in
`ACCESSIBILITY_TESTING.md`.
