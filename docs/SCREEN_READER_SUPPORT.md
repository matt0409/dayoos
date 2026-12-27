# Screen Reader Support (Orca / AT-SPI)

Dayo integrates the standard Linux stack: **Orca**
(orca.gnome.org) over **AT-SPI2** (at-spi2-core). KDE/Qt
and GTK applications expose accessibility trees through
AT-SPI; Orca announces focus, window/application changes,
notifications, and forms for instrumented widgets.

## What Dayo does

- Detects Orca (`orca` on PATH, version), the AT-SPI bus
  launcher, and the session bus; reports honestly when
  absent (install `orca` via App Center — no fake states).
- **Enable**: starts Orca as your user from the button
  press (never a hidden service). **Autostart** option
  writes `~/.config/autostart/dayo-orca-autostart.desktop`
  (removable anytime; disable removes it).
- **Disable**: stops `orca` processes (pkill -x orca) and
  removes Dayo's autostart entry.

```bash
dayo-access screenreader status
dayo-access screenreader enable --autostart
dayo-access screenreader disable
```

## Compatibility (honest)

Announcements cover AT-SPI-instrumented applications —
properly built GTK widgets and Qt widgets (via Qt's
platform accessibility bridge). Custom-drawn widgets,
some Electron/web views, and the installer/login greeter
depend on their own instrumentation; **universal screen
reader compatibility is not claimed**. Dayo's own GUIs
set accessible names/descriptions on controls
(`dayo_access.widgets.annotate`) following
`ACCESSIBILITY_DEVELOPER_GUIDE.md`.

## Testing status

Enable/disable/autostart proven against a stub `orca`
binary + recorded process launch in tests. Live Orca
announcements on a real Plasma session: **NOT TESTED**
(no Orca/KDE in the build sandbox) — see
`ACCESSIBILITY_TESTING.md` for the manual test list.
