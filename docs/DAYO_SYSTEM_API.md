# Dayo System API

The `dayo_sdk` library is the supported way for Dayo apps
to reach OS services. Everything below reads **real**
system state; unavailable data returns `None`/empty with a
`detail` reason — never invented values. No API grants
root or bypasses Polkit.

## System Information API — `dayo_sdk.systeminfo`

```python
from dayo_sdk import systeminfo

systeminfo.os_info()       # /etc/os-release + Dayo VERSION + kernel
systeminfo.cpu_info()      # /proc/cpuinfo model + logical cores
systeminfo.memory_info()   # /proc/meminfo totals (bytes)
systeminfo.storage_info()  # statvfs per /dev mount (use_percent...)
systeminfo.hardware_info() # Phase 9 Device Manager when installed,
                           # else honest proc fallback
systeminfo.overview()      # all of the above, one dict
```

## Notification API — `dayo_sdk.notify`

```python
from dayo_sdk import notify

result = notify.send("Build finished", "app_1.0.0.deb is ready",
                     app_name="My App", urgency="normal")
# {"sent": True} on a desktop with notify-send;
# {"sent": False, "reason": "notify-send not available..."} headless.
```

Urgency is `low|normal|critical` (validated). Declaring the
`notifications` permission (APPLICATION_PERMISSIONS.md) is
required for catalog listing. Notification *actions*
(buttons) need D-Bus `ActionInvoked` handling — documented
as a future binding; the SDK does not pretend otherwise.

## Settings API — `dayo_sdk.settings` (read-only in 1.0)

```python
from dayo_sdk import settings

settings.theme_info()   # ~/.config/kdeglobals: color scheme,
                        # look-and-feel package, font
settings.read_key("KDE", "LookAndFeelPackage")
settings.personalization()
```

Writes are intentionally absent: KDE/KConfig owns user
settings and the running session applies them. Apps persist
their *own* preferences with QSettings.

## File API — `dayo_sdk.files`

```python
from dayo_sdk import files

files.open_dialog()       # {"path": ...} via QFileDialog (GUI only)
files.save_dialog()
files.directory_dialog()
files.check_access("~/Documents/x.txt", ["filesystem:xdg-documents"])
# {"allowed": True/False, ...} — least-privilege scope check
```

Dialogs require PyQt6 + a display; headless they return
`{"path": None, "detail": ...}` instead of a fake path.

## Application API — `dayo_sdk.engine` / `manifest` / `packaging`

```python
from dayo_sdk import engine, manifest, packaging

engine.sdk_info()                       # versions, languages, templates
manifest.validate_project(".")          # full pre-package validation
packaging.build_deb(".")                # real .deb via dpkg-deb
packaging.build_flatpak_manifest(".")   # manifest JSON (honest scope)
packaging.install_deb(path, confirm=True)  # pkexec dpkg, confirmed
```

There is no API for silent installs, auto-updates of third-
party apps, or privilege escalation — by design (§9).
