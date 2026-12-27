# Dayo Backup Verification

Phase 19 schedules and reports verification; the Backup
Manager (Phase 6, `dayo_backup.engine`) does the actual
backup/restore work. This page covers the verification side.

## What verification means

For the newest completed backup at a destination, every
file's SHA-256 is recomputed and compared with the backup
manifest written at backup time (`verify_backup`). A
backup is "verified clean" only when zero files fail.
Verification is read-only: it never modifies the backup,
and a failed verification never triggers a restore or an
overwrite.

## Commands

```bash
dayo-maintenance verify-backups       # newest backup per configured destination
dayo-maintenance plan backup-verify   # destinations that would be checked
dayo-maintenance run backup-verify --yes   # same, recorded in history
```

Configure destinations in the Maintenance Center settings
or `backup_destinations` in
`~/.config/dayoos/maintenance.json`; with none configured
the Health Center backup check is honestly `unknown`
("no backup destinations configured").

## Scheduling

Add `backup-verify` to the weekly (or daily) preset —
it is auto-safe and runs low-priority under the systemd
timer (MAINTENANCE-SCHEDULER.md). Results land in
maintenance history; failures raise the `backup_failed`
notification category (throttled, configurable).

## Destination monitoring (from backup state)

Per destination the Backup Manager keeps `state.json`
(last success, next due, retention). The Health Center
backup check reads: missing destination → warning;
newest backup older than `thresholds.backup_max_age_days`
(14) → warning ("overdue"); no completed backups →
warning. Missing-backup detection is therefore: configured
destination + state older than the threshold, or no
`state.json` at all after the first backup was due.

## Restore safety

- Restore always requires explicit confirmation in the
  Backup Manager — Phase 19 never restores.
- A new backup never overwrites a destination's verified
  backup silently; the Backup Manager's own retention and
  confirmation rules apply (Phase 6 docs).
- "Isolated restore testing" (restoring into a scratch
  directory to prove readability) is done with the Backup
  Manager's verify + a scratch restore by the user;
  Dayo does not automate restores into live locations.

## Which backup technology?

Phase 6 evaluates the destination filesystem: rsync-based
file backups by default, Btrfs snapshots where the
filesystem is Btrfs (`btrfs_snapshot_status`). Verification
works the same for file backups; Btrfs snapshot integrity
is the filesystem's scrub (STORAGE-HEALTH.md). restic/borg
are not bundled; if a destination is a restic/borg repo,
verify it with that tool from a terminal — Dayo will not
claim a verification it did not perform.
