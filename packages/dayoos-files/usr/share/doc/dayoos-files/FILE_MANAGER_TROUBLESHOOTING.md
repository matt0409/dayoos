# File Manager Troubleshooting

## "Permission denied" when opening/copying

Check owner/mode: `dayo-files perms <path>`. If you do not own
the file and lack rights, ask the owner or copy with your
administrator tools. Dayo protects system paths from chmod
(see `FILE_PERMISSIONS.md`).

## "No space left on device"

`dayo-files low-space` names the full volume.
`dayo-files analyze` + `STORAGE_CLEANUP.md` preview show what
can be freed. Dayo never deletes your files to make room.

## USB drive not visible / mounted read-only

Storage Center > Disks & Partitions reads `lsblk` live; a
drive can be absent because it is not detected by the kernel
(cable/port), is not partitioned, or its filesystem driver is
not installed (`FILESYSTEM_SUPPORT.md`). Read-only mounts
(e.g. NTFS without ntfs-3g, or error-recovered mounts) accept
no writes — copy data off, then diagnose the driver/mount.

Safe removal: eject from Storage Center (`udisksctl eject`)
before unplugging. Never pull a drive mid-write.

## Search finds nothing

Live search walks from where you launched it (`--root`).
Indexed search finds only what the opt-in index contains —
check `dayo-files index status`; sensitive dirs are excluded
by design. Content search matches text-decodable files only.

## Trash looks empty in Dolphin but not here (or vice versa)

Both use the freedesktop XDG Trash under your home. If a
removeable-drive Trash (`$mount/.Trash-$uid`) is involved,
both managers show it only while that volume is mounted.

## Archive extraction refused

Traversal/link/device members are refused by design
(`ARCHIVE_MANAGEMENT.md`). Extract with a tool you trust after
inspecting `dayo-files archive list` output — or ask the
archive sender for a clean copy.

## SMART says UNKNOWN

Normal on USB bridges and virtual disks
(`SMART_DISK_HEALTH.md`). It does not mean the disk is fine
or broken — it means no reading was available.

## Audit trail

`dayo-files history` shows recent Dayo Files operations
(path + outcome only, no contents, no secrets).
