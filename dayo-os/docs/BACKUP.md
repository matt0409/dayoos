# Dayo OS — Backup & Recovery

Open **Settings → Backup & Recovery**. Backups need a signed-in account. Guest mode keeps data only in the browser and is not backed up to the server.

## What is backed up

Every Dayo OS item saved to your account is included. Each item is one `dayo_*` key:

| Area | Items |
|---|---|
| Desktop layout | icon positions, icon labels, icon pictures, pinned apps, shortcuts, desktops, hidden icons, folders on the launch pad |
| Settings and theme | `dayo_settings` (theme, accent, brightness, volume, dock, and so on), `dayo_welcomed` |
| Wallpaper | your custom wallpaper (`dayo_wallpaper`, re-encoded at up to 1920 px) |
| Applications | installed apps, runtime settings (`dayo_installed`, `dayo_runtimes`) |
| Files and documents | your Dayo OS file system: folders, text files, and other items saved in it (`dayo_fs`), recent files |

## What is NOT backed up

| Item | Why |
|---|---|
| Password | The server keeps only a scrypt hash, and hashes are never placed in a backup. |
| Two-factor (2FA) setup | The secret is never included. Re-enable 2FA after a restore if needed. |
| Active sessions | Sessions are short-lived and tied to a device. |
| App permissions | Security settings are not restored from a backup, so a restore cannot grant access to anything. |
| Security event log | It is an audit trail and stays on the server as it is. |
| Guest-mode data | Kept only in this browser's local storage. |
| Files on your real computer | Dayo OS only sees its own storage. |

## Where backups are stored

- **Server copies:** `server/data/backups/<account-id>/<backup-id>.bak`. Each file is encrypted with the server's data key (AES-256-GCM, with the account and backup ID bound in as associated data). The record of each backup (label, time, item count, checksum) is in `server/data/db.json`.
- **Downloaded archives:** a single `.dayo-backup.json` file. The payload is encrypted with a passphrase you choose (scrypt key derivation, then AES-256-GCM). Dayo OS does not store that passphrase.
- Deleting an account removes its backup files.

## Schedules and retention

- Automatic backups: **Off**, **Daily**, or **Weekly**. The server checks every minute whether one is due. It runs while the server is running, so a machine that is switched off will not produce backups during that time.
- Keep the newest *N* scheduled backups (1–30, default 7). Older scheduled backups are removed automatically.
- Safety copies made before a restore are kept (the newest five).
- Manual backups are kept until you delete them, up to 20.

## Integrity checks

- Each item has its own SHA-256 checksum and byte count. A root checksum covers the whole set, so a changed, missing, or extra item is detected.
- **Verify** re-reads the backup file and checks every checksum.
- A damaged file is reported as *corrupted* and is never restored. A file that has gone missing is listed as *File missing*.
- On server start, temporary files from interrupted writes, and backup files that no record points to, are removed. A backup is written to a temporary file and renamed only when complete, so an interrupted backup never appears in the history.

## Restore, preview and undo

1. **Preview** shows how many items would be new, changed, removed or unchanged. Nothing changes at this step.
2. **Restore** needs your account password (and your 2FA code if enabled), plus typing `RESTORE`. A safety copy of the current data is made first.
3. **Undo last restore** puts the data back to the state before the last restore. It needs the same confirmation.
4. Restores replace the items in your account with the items in the backup. Passwords, sessions and permissions are not changed.

## Downloading and importing

- **Download** asks for a passphrase of at least 12 characters, then saves an encrypted `.dayo-backup.json` file. The passphrase is never stored.
- **Import** checks the file first: it must be a Dayo OS backup, the passphrase must be correct, the format version must be supported, the key-derivation settings must be within limits, and every checksum must match. An imported file is added to the history. It changes nothing until you restore it.

## What cannot be recovered

- **A forgotten account password.** There is no reset that brings back data. Keep your password safe.
- **Data deleted before the last backup**, unless an older backup still has it.
- **A downloaded archive whose passphrase is lost.** It cannot be opened, by anyone.
- **A server backup whose file was removed** and has no downloaded copy. The record is kept and shown as *File missing*, but its content cannot be recovered.
- **Anything outside Dayo OS** (for example, files on the host computer, or data in other apps).
- **Guest-mode data** after the browser's site data is cleared.

## Limits

- Up to 200 items per backup, each up to 4 MB, and up to 16 MB in total (the same limits as normal saving).
- Up to 20 manual backups per account.
- Archives up to 32 MB.

## Security notes

- Backup and restore actions are recorded in the security event log (`backup_created`, `backup_downloaded`, `backup_imported`, `backup_restored`, `backup_deleted`).
- Every backup request checks the signed-in session, the CSRF token, and the origin. A backup belonging to one account cannot be read by another (the tests check this).
- The server key protects server copies. Anyone who has both the server data directory and the server key can read them. Keep the key file (`master.key`) backed up separately and private.
