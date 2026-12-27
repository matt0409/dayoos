# Dayo System Health Center

The Health tab of **Dayo Maintenance Center**
(`dayo-maintenance-center`) and `dayo-maintenance status`
report the live state of 15 subsystems. Every status comes
from a measurement on the running system; where a
measurement cannot be made, the honest status is
**Unknown** or **Not supported** — never an invented value.

## Statuses — and deliberately no score

Each check returns exactly one of:

| Status | Meaning |
|---|---|
| `healthy` | measured within thresholds |
| `warning` | measured, outside warning thresholds |
| `critical` | measured, outside critical thresholds |
| `unknown` | could not be measured right now (e.g. no systemd bus) |
| `not_supported` | the hardware/service for this check is absent |

There is **no aggregate health score or percentage**. A
single number would hide which subsystem needs attention
and would imply precision the measurements do not have.
The summary line counts statuses only, e.g.
`7 healthy, 0 warning, 0 critical, 5 unknown, 3 not supported`.

## The 15 checks and their real sources

| Check | Source on the system |
|---|---|
| CPU | `/proc/loadavg` scaled by core count |
| RAM | Performance Center memory figures |
| Storage | `statvfs` per `/dev` mount (`use_percent`) vs thresholds |
| Filesystem | mount table: read-only `/dev` mounts are critical |
| Disks (SMART) | Device Manager → smartctl data when installed |
| GPU | Device Manager GPU inventory |
| Temperatures | Performance Center sensor readings |
| Battery | Performance Center battery info |
| Network | Device Manager interface operstate |
| Services | `systemctl --failed` |
| Boot | error-severity journal lines this boot |
| Packages | `dpkg --audit` |
| Updates | Update Center overview (pending security updates, lock) |
| Backup | newest backup age per configured destination |
| Security | Security Center firewall status (nftables) |

## Thresholds (config)

`~/.config/dayoos/maintenance.json` (created on first run),
section `thresholds`: `disk_warn_percent` (85),
`disk_critical_percent` (95), `ram_warn_percent` (90),
`ram_critical_percent` (97), `load_warn_per_core` (1.5),
`temp_warn_c` (85), `temp_critical_c` (100),
`backup_max_age_days` (14), `battery_warn_percent` (20).

## History

Every "Measure health now" appends one JSON line (timestamp +
per-check status) to the data home
(`health-history.jsonl`). Open History in the Maintenance
Center, or read the file directly:
`dayo-maintenance history` shows task history;
`python3 -c` over the JSONL gives the health trend.

## Limitations

- SMART needs `smartmontools` and a directly-attached disk;
  otherwise the check is `not_supported`.
- Temperatures/battery depend on sensors being exposed by
  the kernel/hardware; a desktop or VM typically reports
  `not_supported`.
- In containers/VMs without systemd, services/boot checks
  degrade to `unknown` rather than guessing.
