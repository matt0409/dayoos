# Phase 19 Audit — Long-Term Support, Maintenance & Automatic Recovery

Date: 2026-12-27 · Base: Phase 18 (`92463b3`, PR #13)
Method: read the live code of every reused component
before writing new code; probed the sandbox for real tool
availability. Findings below drove the implementation.

## 1. What already existed (reuse, don't duplicate)

| Need | Existing owner | Reuse point (verified in code) |
|---|---|---|
| Backup verify/list, snapshot capability | Phase 6 `dayo_backup.engine` | `verify_backup()` (manifest SHA-256), `list_backups()`, `btrfs_snapshot_status()`, per-destination `state.json`, profiles + `next_run`/`is_due` |
| Update overview, lock, snapshot capability, rollback guidance, package repair | Phase 11 `dayo_updates.engine` | `overview()` (reboot_required, lock, last_successful_update…), `snapshot_capability()`, `rollback_guidance()`, CLI `dayo-updates repair` |
| CPU/RAM/temps/battery/boot timings, profiles | Phase 13 `dayo_perf.engine` | `overview()`, `temps_info()`, `battery_info()`, `boot_analysis()` |
| Devices, GPU, network, storage + SMART | Phase 9 `dayo_devices.engine` | `gpus()`, `network_interfaces()` (`operstate`/`kind`), `storage_devices()` with `smart{}` sub-dicts |
| Firewall status | Phase 14 `dayo_security.engine` | `firewall_status()` |
| AI explanation surface | Phase 17 `dayo_ai.engine` | `Assistant().status_report()` / `.ask()` — read-only text only |

## 2. What did not exist (built in Phase 19)

- No health aggregation, no maintenance tasks, no recovery
  framework, no diagnostics center, no crash reporting, no
  lifecycle view, no kernel inventory, no scheduler, no
  maintenance notifications, no GRUB recovery entries.
- No `grub.cfg` ships in the repo (generated at build /
  by grub-mkconfig on the installed system) → boot work is
  (a) read-only inspection of the installed config,
  (b) a `/etc/grub.d/41-dayo-recovery` snippet installed
  by ISO hook 100, (c) a validated, confirmed repair plan.

## 3. Sandbox reality (evidence limits)

Present: `systemctl`/`journalctl` binaries (no bus in the
sandbox — queries degrade honestly), `dpkg`, `apt-get`
(simulation works), `lsblk`. Absent: `coredumpctl`,
`smartctl`, `e2fsck`, `tune2fs`, `blkid`, `pkexec`,
`fstrim`, PyQt6 display, systemd timers, GRUB. Therefore
Phase 19 proves logic with fixtures/stub runners and
reports live behaviour as NOT TESTED where applicable.

## 4. Config-shape traps found during implementation

- Phase 19 config (written Phase 19, before scheduler):
  flat keys — `scheduler.{daily,weekly,monthly}_enabled`,
  `scheduler.{daily_at,weekly_day,weekly_at,monthly_day}`,
  top-level `tasks` map, `notifications.{low_disk,…}`.
  The first scheduler/notify draft assumed nested shapes;
  caught by unit tests and aligned to the flat config
  (documented in MAINTENANCE-SCHEDULER.md).
- `filesystem_rows()` keys are `mountpoint/use_percent/
  free_gb` (statvfs-derived) — tests use exactly these.
- Phase 13 overview memory keys are heuristic-defensive in
  `check_ram` (multiple candidate keys, `unknown` when
  absent) — matches the no-fabrication rule.

## 5. ISO/build integration points (test-enforced)

`build/packages.{trixie,resolute}.list` (+1 package each),
`build/build.sh` strip regex, SBOM regen
(`release/dayoos-1.0.0-{trixie,resolute}-amd64.spdx.json`
118/117 components per generator count), Phase 16 count
test bumped 117/116 → 118/117, new hook
`100-maintenance-defaults.sh` (grub snippet install).

## 6. Design decisions

1. **Statuses, no score.** 15 checks →
   healthy/warning/critical/unknown/not_supported with
   evidence strings. `summarize()` counts only.
2. **Plan-then-run tasks.** Dry-run measurement precedes
   every mutation; admin tasks go through
   `pkexec dayo-maintenance __admin-run <id>` with a
   closed allowlist + polkit policy shipped in-package
   (`org.dayoos.maintenance.*`).
3. **Scheduled = auto-safe only.** Admin tasks are
   filtered out of presets in code, not just config.
4. **Recovery = allowlisted repairs + recovery points +
   re-detect verification.** Hardware failure is detected
   and explained, never "repaired".
5. **Real systemd user timers**, rendered from config,
   `Persistent=true`, low priority. Lingering is manual
   guidance, never silent.
6. **Redaction default-on for exports**; raw on-screen
   view stays local. Crash exports are metadata-only.
7. **AI explains, never acts.** Phase 17 `Assistant` is
   consulted read-only; repairs always need the normal
   confirmation path.
