# Dayo Crash Reporting

The Crashes tab and `dayo-maintenance crashes` list real
crash evidence from local sources only:

| Source | Tool |
|---|---|
| systemd-coredump | `coredumpctl list` (when installed) |
| Core files | `/var/lib/systemd/coredump`, `~/.local/share/coredump` (metadata only: name, size, mtime) |
| Kernel segfault lines | `journalctl -g segfault` |
| apport-style | `/var/crash` if present (Ubuntu); Debian default has no apport — reported as such |

## Privacy rules

- Core dump **contents** are never read into reports,
  never uploaded, never attached to exports. Exports
  contain program names, timestamps, signals and sizes.
- No passwords, messages, or unrelated user files are
  collected — crash metadata only.
- Repeated failures are summarised per program so a
  crash-looping app stands out
  (`repeated_crashes` notification category, throttled).

```bash
dayo-maintenance crashes
dayo-maintenance crash-export ~/dayo-crashes.json
```

## Troubleshooting suggestions

For a crashing program, in order:

1. Update it (App Center / Update Center).
2. Reinstall it if it crashes on every launch.
3. Check Diagnostics for storage errors corrupting app data.
4. Run it from a terminal to see its own output:
   `<program> 2>&1 | head`.

## Enabling coredumps

Debian does not install systemd-coredump by default:

```bash
sudo apt install systemd-coredump
```

After installing, crashes record via `coredumpctl` and
appear in the Crashes tab with signal information.
Kernel core pattern handling is the distro default;
Dayo does not change it.
