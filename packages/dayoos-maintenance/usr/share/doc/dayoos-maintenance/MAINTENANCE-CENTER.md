# Dayo Maintenance Center

Native long-term support tooling for Dayo OS (Phase 19):
measured system health, automated maintenance, guided
recovery, boot recovery, diagnostics, crash reporting,
support lifecycle, kernel/storage maintenance, a real
systemd-timer scheduler, and throttled notifications.

Full documentation lives in the Dayo OS repository under
`docs/`:

- `SYSTEM-MAINTENANCE.md` — the maintenance engine and tasks
- `SYSTEM-HEALTH-CENTER.md` — measured health checks (no score)
- `AUTOMATIC-RECOVERY.md` — detect → explain → recovery point →
  confirm → allowlisted repair → verify → log
- `BOOT-RECOVERY.md` — GRUB entries, recovery/safe-graphics
  snippet, bootloader repair plan
- `UPDATE-RECOVERY.md` — pre/post-update checks, interrupted
  updates, snapshot honesty (Btrfs vs backups)
- `BACKUP-VERIFICATION.md` — scheduled verification via the
  Backup Manager engine
- `SYSTEM-DIAGNOSTICS.md` — journal/dmesg/package/boot logs,
  built-in explanations, redacted exports
- `CRASH-REPORTING.md` — coredumpctl/journal crash records
- `SUPPORT-LIFECYCLE.md` — versions, channels, support policy
- `KERNEL-MAINTENANCE.md` — kernel inventory & driver guidance
- `STORAGE-HEALTH.md` — SMART, TRIM, filesystem guidance
- `MAINTENANCE-SCHEDULER.md` — systemd user timers
- `RECOVERY-TROUBLESHOOTING.md` — common problems and fixes

Command line: `dayo-maintenance` (see `--help`).
GUI: **Dayo Maintenance Center**.

Honesty rules enforced by the code: statuses come only from
measured data (absent sensors/services report
Unknown/Not supported, never invented values); there is no
aggregate health score; personal documents are never
deleted; destructive repairs are never automatic; the
working kernel is never removed; AI explanations (Phase 17)
are text for the user and can never trigger a repair.
