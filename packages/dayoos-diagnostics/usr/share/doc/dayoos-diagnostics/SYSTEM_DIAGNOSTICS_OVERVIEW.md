# Dayo System Diagnostics Center — Overview

`dayo-diagnostics-center` (+ `dayo-diagnostics` CLI) is the
unified diagnostics surface of Dayo OS (Phase 27). It
**synthesizes** existing live sources — kernel `/proc`/`/sys`,
systemd tools, and the Phase 19/20/25/26 engines — and adds
no monitoring daemon, no second log reader service, and no
competing crash handler.

## Dashboard honesty model

Every area (CPU, memory, GPU, storage, network, battery,
temperatures, services, boot, errors) reports one of:

- `normal` — verified OK by a named source,
- `warning` / `critical` — verified problem,
- `unknown` — cannot be determined right now,
- `not_supported` — hardware/kernel does not expose it.

Overall = the worst **verified** status. Unknowns are listed
separately and are never averaged into a score; there is no
numeric health percentage anywhere in Dayo diagnostics.

## Tabs

Dashboard · Processes · Services · Logs & Crashes · Boot ·
Hardware · Sensors · Health Check · Reports. Each tab names
its source (perf-center, maintenance-center, device-manager,
phase26-storage, kernel-psi, hwmon/thermal, systemd,
journald) so you can see where every number came from.

## Related centers

Performance Center keeps optimization actions; Maintenance
Center keeps recovery/repair execution; Device Manager keeps
device management; Network Center keeps connections;
Storage Center keeps disk operations. Diagnostics observes
and explains, and routes actions to those owners.
