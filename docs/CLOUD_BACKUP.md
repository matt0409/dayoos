# Cloud Backup

Cloud backup integrates the Phase 6 Backup Manager with
your provider. Two honest modes:

1. **Mounted folder**: point a Phase 6 destination at a
   folder your cloud client already mounts (Nextcloud
   desktop sync, rclone mount, etc.). Dayo reports the
   destination facts via Phase 6's `destination_info`.
2. **WebDAV upload**: `dayo-cloud backup upload <dir>`
   uploads a completed local backup through the WebDAV
   provider to `<remote_path>/<backup-name>/…`.

## Verification gate (hard rule)

Uploads run Phase 6's SHA-256 manifest verification
first. A backup that fails verification — or is not a
Dayo backup at all — is **refused**, with the reason
shown. Local copies are never deleted after upload.

```bash
dayo-cloud backup status
dayo-cloud backup upload ~/Backups/2026-12-27-backup
```

## Encryption honesty

Dayo does **not** encrypt uploads itself. Plain file
backups go up as-is over your provider's transport (use
HTTPS WebDAV). For encrypted off-site copies, install
**restic** (or borg) yourself and back up to a restic
repository — Dayo detects their presence and tells you
plainly when they are absent. It never claims encryption
it did not perform.

## What is excluded, defaults

- Sensitive directories are excluded by Phase 6's own
  rules; cloud upload inherits them.
- Retention is yours to manage: Dayo deletes neither the
  local backup nor remote copies automatically.
- Restore uses the Phase 6 Backup Manager as usual,
  against whichever copy (local or downloaded from the
  provider) you point it at.
- Failed/interrupted uploads are reported with counts;
  the local backup is untouched.
