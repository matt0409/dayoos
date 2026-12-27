# Dayo OS Backup & Recovery

Dayo Backup Manager is a native Dayo OS application (Debian 13 / KDE Plasma
base) for protecting your files and system configuration, verifying backups,
and restoring them — including from a dedicated recovery environment that
does not depend on the graphical desktop starting.

```
Dayo Backup Manager (Qt GUI) ─┐
dayo-backup (CLI) ────────────┼─► dayo_backup engine ─► rsync / internal copy ─► destination dir
dayo-backup.timer → service ──┘                      └► Borg (encrypted archives)
Dayo recovery console (tty1) ────────────────────────► same engine + system tools
```

Personal data, configuration backups and (where the filesystem supports it)
Btrfs snapshots are kept separate. Nothing is overwritten silently: restores
that would clash with existing files require an explicit choice, and
overwritten files are first copied to a `.dayo-safety-<timestamp>` folder.

## Quick start

```bash
# Back up your home folders to an external drive (mount it first):
dayo-backup create --dest /mnt/backup/dayoos \
    --source ~/Documents --source ~/Pictures --source ~/Downloads

# Use the defaults (Desktop, Documents, Downloads, Pictures, Videos, Music):
dayo-backup create --dest /mnt/backup/dayoos

# List, verify, restore:
dayo-backup list   --dest /mnt/backup/dayoos
dayo-backup verify --dest /mnt/backup/dayoos --id 20261227-105650-a1b2c3
dayo-backup restore --dest /mnt/backup/dayoos --id 20261227-105650-a1b2c3 \
    --target /home/you --files ~/Documents/notes.txt

# Encrypted, deduplicated backup with Borg (destination is a Borg repo):
dayo-backup create --encrypt --dest /mnt/backup/dayoos-borg \
    --source ~/Documents
dayo-backup export-key --repo /mnt/backup/dayoos-borg --out ~/dayo-borg-recovery.key
```

Or open **Dayo Backup Manager** from the application menu (or right-click a
file in Dolphin → *Back up with Dayo Backup…*).

## Backup types

| Type | What | Privileges |
|---|---|---|
| Personal files | Selected folders/files under home (Documents, Downloads, Pictures, Videos, Music, Desktop, custom) | Your user |
| User configuration | KDE/Dayo user settings (`~/.config/dayoos`, `kdeglobals`, `plasmarc`, `plasma*`) | Your user |
| System configuration | `/etc/dayoos`, hostname/hosts/fstab, NetworkManager connections | **Administrator** (`pkexec`/`sudo`) |
| Borg archive (encrypted) | Deduplicated, compressed, authenticated-encryption snapshots of any of the above | Your user (repo on your drive) |
| Btrfs snapshot | Read-only snapshot of `/` — **only** when the root filesystem actually is Btrfs and `btrfs-progs` is installed; otherwise Dayo says so and offers the alternatives above | **Administrator** |

Full-system *mirror copying* of a running system is deliberately **not**
offered: copying live system files while they change produces unreliable
backups. On Btrfs, snapshots provide the atomic full-system mechanism; on
other filesystems use personal + configuration backups (and reinstall +
restore if the system itself is lost).

## Scheduling

Profiles live in `~/.config/dayoos/backup.json` (user) or
`/etc/dayoos/backup.json` (system). The scheduler is the native systemd
timer `dayo-backup.timer` → `dayo-backup.service`, which runs
`dayo-backup schedule run-due --system` daily at 02:00 and applies each
profile's own frequency (daily / weekly / monthly / custom days / manual).
`Persistent=true` means a run missed because the machine was off happens at
the next boot. No desktop session needs to be open.

```bash
dayo-backup schedule set --name personal --frequency daily --time 02:00 \
    --destination /mnt/backup/dayoos --keep-last 3 --keep-daily 7
sudo systemctl enable --now dayo-backup.timer   # system-wide scheduling
dayo-backup schedule show --system              # last/next per profile
```

Retention keeps the newest N, plus daily/weekly/monthly exemplars, under an
optional byte budget — and **never deletes the only remaining valid backup**.
`dayo-backup prune --dest ...` shows the plan first (dry run); `--apply`
deletes, always after showing what will go.

## Integrity & security

- Every rsync/copy backup writes a `MANIFEST.json` with the SHA-256 of each
  file. `verify` recomputes them and names any missing/changed/corrupt file.
- Backups are built in a `.incomplete-<id>` directory and renamed atomically
  when complete. Interrupted runs stay visibly incomplete and are never
  listed or restored as valid.
- A per-destination lock prevents two writers at once.
- Free space is checked before copying and before restoring.
- Encrypted backups use **BorgBackup's** authenticated encryption
  (`repokey-blake2`). Dayo stores no passphrase. The Borg key is protected by
  your passphrase; export a recovery key (`export-key`, written `0600`) and
  store it **separately from the backup drive**. Without passphrase and key,
  the encrypted backup cannot be recovered — there is no Dayo back door.
- Unencrypted (rsync/copy) backups are exactly that: unencrypted. Dayo does
  not claim otherwise.
- System operations go through polkit (`org.dayoos.backup.manage`,
  administrator authentication): `pkexec dayo-backup ...`.

## Restoring

```bash
dayo-backup restore --dest /mnt/backup/dayoos --id <id> \
    --target /home/you                      # nothing if conflicts differ
dayo-backup restore ... --skip-conflicts    # keep current files
dayo-backup restore ... --overwrite         # safety copies made first
```

Restoring into `/` restores original locations (`/home/you/...`); restoring
into another folder reproduces the same paths under it. Integrity is
verified before restoring unless you explicitly pass `--skip-verify`.

## Recovery environment

Boot the ISO/USB and choose **Dayo OS recovery tools** in the GRUB menu
(kernel flag `dayoos.mode=recovery`). A console application starts on tty1 —
independent of KDE/sddm — offering:

- Start normal Dayo OS
- Restore from a backup (with integrity verification and conflict handling)
- Inspect storage devices (real `lsblk`/`df`)
- Read-only filesystem check (`fsck -n` on a `/dev/...` you specify)
- Repair the UEFI boot entry (validated ESP check + typed confirmation
  before `efibootmgr` changes anything)
- View backup status and logs (`journalctl -u dayo-backup`)
- Restart / shut down

## Storage destinations

Any mounted, writable directory works: internal drives, USB drives,
secondary partitions, mounted network shares (NFS/SMB/SFTP mounts), etc.
Dayo asks the kernel (`statvfs`, `lsblk`, `df`) what is actually there and
reports free space before it starts; unavailable devices are reported, never
invented. For a network *host* without a mount, mount it first (or use Borg
with its built-in SSH transport to a `user@host:path` repository).

## Troubleshooting

| Symptom | Check |
|---|---|
| “Destination does not exist” | Mount the drive; `lsblk` / `df -h` |
| Backup marked incomplete | See `MANIFEST.json` → `errors`; fix permissions/space, re-run |
| Verify fails | The named file changed or is corrupt — restore other files, re-backup |
| Schedule not running | `systemctl status dayo-backup.timer`; `dayo-backup schedule show --system` |
| Encrypted backup will not open | Wrong passphrase, or missing Borg key — use your exported recovery key via Borg |
| Btrfs snapshot “unavailable” | Root is not Btrfs (see `dayo-backup snapshot status`) |
