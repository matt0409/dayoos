# Dayo OS Phase 27 Audit — Monitoring, Diagnostics & Troubleshooting

Date: 2026-12-27 · Branch: `arena/3488905e-dayoos` (session
branch; PRs stack per phase) · Base: Phase 26 merged state
(`main` includes Phases 1–25; Phase 26 in PR #16).

## 1. Real stack (verified in-repo)

- **Base**: Debian 13 trixie primary (Ubuntu resolute list
  also maintained), amd64 primary / arm64 experimental,
  KDE Plasma + SDDM + GRUB + Calamares, Qt6/PyQt6 GUIs,
  Python 3 stdlib engines in `/usr/lib/python3/dist-packages`.
- **Init/logs**: systemd + journald are the system service
  manager and log infrastructure in the ISO.
- **ISO diagnostic-adjacent packages already present**:
  `pciutils` (lspci), `usbutils` (lsusb), `smartmontools`,
  `lm-sensors` — in both trixie and resolute lists.
  `lshw`/`dmidecode` are **not** in the lists and are not
  added: dmidecode needs root for most fields and `/sys`
  DMI + lspci/lsusb cover the same ground unprivileged.

## 2. Existing components to reuse (not fork)

| Phase | Package | Reused surface |
|---|---|---|
| Performance | `dayoos-performance` (`dayo_perf.engine`) | `parse_meminfo`, `parse_cpu_stat`/`cpu_percent`, `parse_loadavg`, `parse_pressure`, `parse_diskstats`/`disk_rates`, `parse_netdev`/`net_rates`, `processes_snapshot`/`process_rates`, `measure()` |
| Maintenance | `dayoos-maintenance` (`dayo_maint`) | `health.check_*` (cpu/ram/storage/filesystem/disks/gpu/temperatures/battery/network/services/boot/packages/updates/backup/security), `crash.collect`/`coredump_entries`/`suggestions`, `diagnostics.query_journal`/`failed_units`/`kernel_log`/`redact_text`/`build_report`, `notify.notify` |
| Devices | `dayoos-devices` (`dayo_devices.engine`) | `pci_devices()`, `gpus()`, compat statuses, kernel/driver info |
| Network | `dayoos-network` (Phase 25) | connection state concepts; live fallback `/sys/class/net` + `/proc/net/dev` |
| Files/Storage | `dayoos-files` (Phase 26) | `storage.volumes()`, `disks.disk_health()` (SMART) |

Phase 27 adds **no monitoring daemon, no second journal
reader service, no competing crash handler** (apport/abrt
evaluated and rejected: maint.crash already reads
coredumpctl + journal; systemd-coredump is the base-system
mechanism). The Diagnostics Center is an on-demand
synthesis layer + Process/Service/Log management UIs.

## 3. Sandbox reality (probed 2026-12-27)

| Capability | Sandbox | Consequence |
|---|---|---|
| `/proc/stat`, `/proc/meminfo`, `/proc/loadavg`, `/proc/diskstats`, `/proc/net/dev`, `/proc/<pid>/stat` | present, live | CPU/mem/load/disk/net/process readers provable live |
| `/proc/pressure/*` (PSI) | **absent** (kernel lacks it here) | pressure = unknown in sandbox; code reads it on Dayo kernel |
| `systemctl`, `systemd-analyze` | binaries present (systemd 252), **no bus** | service/boot live actions degrade to unknown + reason; argv builders + parsers fake-runner/fixture tested |
| `journalctl` | works for user-visible slice (group hint shown) | log listing partially provable; parsers fixture-tested |
| `dmesg` | readable | kernel log provable |
| `lspci`/`lsusb`/`lshw`/`dmidecode`/`sensors` | absent in sandbox (lspci/lsusb/sensors present in ISO) | hardware/sensor paths capability-gated; `/sys` fallbacks (DMI absent here, hwmon absent here) |
| cpufreq, hwmon, thermal zones, battery | absent/empty in sandbox | frequency/sensors/battery = unknown here, real code paths read `/sys` when present |
| `smartctl`/`nvme` | absent | disk health delegates to Phase 26 (unknown) |
| KDE/display | absent | GUIs compile-checked only |

## 4. Design decisions

1. **Reuse-first**: `dayo_diag.engine` lazy-imports
   `dayo_perf` (measure/snapshot), `dayo_maint` (health
   checks, crash collect, redact, notify), `dayo_devices`
   (pci/gpus), `dayo_files` (volumes/SMART) with the
   established dev-tree fallback; each delegation is
   labelled with its source in output. Native `/proc`/`/sys`
   readers cover only what those engines don't expose
   (per-core CPU%, process tree/ppid/details, hwmon/thermal
   enumeration, battery detail, net iface operstate).
2. **Status honesty**: every dashboard area is one of
   `normal | warning | critical | unknown | not_supported`
   with evidence strings. Overall = worst known status;
   unknowns listed separately. **No numeric health score**
   is computed from missing data (Maintenance already
   refuses scores; Phase 27 keeps that rule).
3. **Process actions**: signals via `os.kill` only with
   explicit confirmation; SIGKILL needs a second force
   flag; PID 1, kernel threads, own PID, and critical
   session/system process names are protected; ownership
   errors surface honestly. Renice attempted via
   `os.setpriority` (unprivileged raise fails honestly);
   lowering needs root → plan printed.
4. **Service actions**: `systemctl` argv builders with
   confirmation; critical-unit warnings (systemd-*,
   dbus, NetworkManager, sddm, ssh, cron, polkit…);
   enable/disable shows the effect on boot transactions;
   execution needs the bus (and polkit for system units) —
   builders + fake-runner tested, live applies
   IMPLEMENTED BUT NOT HARDWARE-TESTED.
5. **Logs**: journalctl argv (priority/unit/since/boot/
   grep) + parser; error grouping via normalization
   (digits/hex/paths); `/var/log` fallback reads;
   redaction reuses maint's `redact_text` when importable
   with a local equivalent fallback; exports always
   preview-first, never uploaded.
6. **Boot**: `systemd-analyze time/blame/critical-chain/
   security` parsers; fallback to journal boot-window
   timestamps + `/proc/uptime` + `btime`; slow-service
   identification from blame data; recommendations are
   guidance only — never auto-disable.
7. **Reports**: TXT/JSON/HTML from one dict; PDF only if
   a converter (pandoc/weasyprint) exists, else explicit
   not-supported note. Section selection supported.
8. **Alerts**: evaluated when the app runs or on demand
   (`alerts-check`); dedup by key within a configurable
   window; delivery via `dayo_maint.notify` when
   importable, else audit-only. No background daemon.
9. **AI intents** separate verified facts from possible
   causes and never execute; LLM explanation optional via
   Phase 17 with built-in fallback.

## 5. Deliverables

Package `dayoos-diagnostics` (`dayo_diag` 12 modules:
proc, config, audit, sysinfo, processes, services, logs,
boot, sensors, health, crash, reports, alerts, engine —
counted at build), CLIs `dayo-diagnostics` +
`dayo-diagnostics-center` GUI (Dashboard/Processes/
Services/Logs/Boot/Hardware/Sensors/Health/Reports),
desktop+icon, debian packaging, 16 docs (SYSTEM_
DIAGNOSTICS_OVERVIEW … DIAGNOSTICS_TROUBLESHOOTING),
~40 tests, ISO lists + build.sh regex + SBOM + Phase 16
counts (125→126 / 124→125).
