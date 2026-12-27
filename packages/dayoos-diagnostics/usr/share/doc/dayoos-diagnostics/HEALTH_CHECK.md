# Automated System Health Check

`dayo-diagnostics health` (GUI tab "Health Check"). One
pass over every check; results saved to bounded local
history (`~/.local/state/dayoos/diagnostics/health-history.json`,
cap configurable, default 200).

## Checks

Delegated verbatim from Maintenance Center (source-
labelled): CPU load, RAM, storage space, filesystems,
disks, GPU, temperatures, battery, network, services,
boot, packages, pending updates, backup status, security
posture. Native Diagnostics additions: kernel PSI memory
pressure, OOM-kill counters, sensor critical thresholds
(hwmon `*_crit` beats config), failed-unit count,
journal error volume this boot, crash recency (alerts).

## Scoring — deliberately none

Overall = worst **verified** status
(`critical` > `warning` > `normal`); `unknown` and
`not_supported` checks are listed by name and excluded
from the verdict. There is no percentage score computed
from missing information — a machine with six unknowns
and zero warnings reports "unknown areas: …", not "87%
healthy". Each check carries evidence (the numbers it
used) and a safe recommendation.

## Scheduling & actions

Scans are manual or app-triggered; `alerts-check`
evaluates notification-worthy conditions with dedup.
There is no background daemon and no automatic disruptive
action — recommendations route to the owning centers
(Recovery for failed boot services/updates, Backup for
backup status, Storage Center for disks).
