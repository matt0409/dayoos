# Dayo OS Phase 13 — Performance audit (pre-implementation)

Date: 2026-12-27. Scope: existing performance tools, startup surface,
and a measured sandbox baseline. **Sandbox ≠ Dayo ISO hardware**;
numbers below characterize this dev host only and are used to validate
that the new monitoring math produces sane values.

## What already exists (reuse, don't duplicate)

- **Device Manager (Phase 9)** `dayo_devices.engine`: `gpus()` (vendor
  from PCI ids, driver, glxinfo renderer, DRM outputs), `cpu_info()`,
  `memory_info()`, `storage_devices()`, `network_interfaces()`,
  `smart_health()`. Phase 13 reuses these for static info and adds
  live-rate monitoring (CPU%, disk KiB/s, network rates) on top.
- **Backup (Phase 6)**: config snapshots reused to guard privileged
  performance changes (optional, soft-fail if unavailable).
- **lm-sensors + smartmontools** already in both ISO package lists.
- No `power-profiles-daemon`, `mesa-utils`, or `sysstat` in the lists
  (Phase 13 adds the first two; sysstat unnecessary — /proc readers).

## Startup surface in the ISO (from package lists, unmeasured)

sddm (display manager), NetworkManager, plasma/KWin stack, baloo file
indexer (via desktop), Dayo user timers (backup check, update check),
polkit, cron. Boot-time offenders cannot be named without
`systemd-analyze blame` on a real boot — Phase 13 ships that analysis
(startup tab + diagnostics) instead of guessing.

## Sandbox baseline (2026-12-27, dev host — NOT Dayo ISO results)

| Metric | Value |
|---|---|
| CPUs | 2 |
| MemTotal | 4,034,452 kB (~3.85 GiB) |
| MemAvailable | 3,723,188 kB (~3.55 GiB) |
| SwapTotal | 0 |
| Load average | 0.15 / 0.09 / 0.04 |
| Processes | 80 |
| python3 startup (median of 5) | 10.7 ms |
| /tmp write 16 MiB | ~1642 MB/s (page-cache/overlay) |
| /tmp read 16 MiB | ~2005 MB/s |
| systemd-analyze | present, bus unavailable in sandbox → boot analysis reports "unavailable" here |
| powerprofilesctl / glxinfo / sensors / lspci | absent (engine must degrade gracefully) |
| /sys/class/{drm,hwmon,power_supply} | empty on this host |

## Gaps Phase 13 closes

No live CPU/mem/disk/net rates anywhere; no startup-service manager
with safeguards; no power profiles; no diagnostics rules; no
benchmark harness; KDE effects not user-controllable; caches
(apt/journal/thumbnails) not previewable. All are built in
`packages/dayoos-performance` on /proc, /sys, systemd-analyze,
power-profiles-daemon (D-Bus), and KWin D-Bus — no fake metrics.
