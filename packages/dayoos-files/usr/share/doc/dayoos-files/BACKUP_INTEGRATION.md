# Backup Integration (Phases 6 & 19)

Dayo Files provides **visibility**, not a second backup
engine. Backup creation, verification, scheduling, and
restore remain Dayo Backup (Phase 6) / maintenance integration
(Phase 19).

## What Files reads

`dayo-files backups [dest...]` (default `~/Backups`) lists
each destination via the Phase 6 engine's `list_backups()`:
backup id, creation time, recorded status, partial flag —
plus the destination's real size on disk. The Storage Center
Network & Cloud tab shows the same summary.

## Honesty rules

- A backup is called **complete** only when its manifest
  status is `complete` and it is not flagged partial. Dayo
  Files never upgrades that verdict on its own.
- "Valid" is never claimed without verification: run
  verification/restore in Dayo Backup, which owns checksums
  and restore points.
- Files never overwrites, prunes, or deletes backups.
  Retention/rotation decisions belong to the backup engine's
  policy, confirmed by you there.

## Browsing a backup

Backup destinations are ordinary directories: browse them in
the File Manager to inspect contents read-only. Restoring is
a Dayo Backup operation (it knows about manifests, partials,
and overwrite confirmations); Files deliberately has no
restore button that could bypass those checks.
