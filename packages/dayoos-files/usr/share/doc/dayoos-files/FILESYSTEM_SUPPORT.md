# Filesystem Support

Support is limited to drivers actually installed and exercised
on the Dayo image. Dayo **detects** filesystems from
`/proc/mounts`/`lsblk` and reports mount flags; it never claims
support for a driver that is not present.

## In the Dayo image (Debian trixie)

| Filesystem | Driver/packages | Dayo behaviour |
|---|---|---|
| ext4/ext3/ext2 | kernel + `e2fsprogs` | read/write, fsck plans |
| Btrfs | kernel + `btrfs-progs` | read/write, fsck plans |
| XFS | kernel + `xfsprogs` (via dependencies) | read/write where tools present |
| FAT32/vfat | kernel + `dosfstools` | read/write, format plans |
| exFAT | kernel + `exfatprogs` where present | read/write where present |
| NTFS | `ntfs-3g` where present | read/write if ntfs-3g installed; otherwise kernel read-only fallback with a warning |
| F2FS | kernel + `f2fs-tools` where present | read/write where present |
| ISO9660/UDF | kernel | read-only (install media) |
| tmpfs/overlayfs | kernel | reported as-is |

## Honesty rules

- If a driver is absent, Dayo says so (mount attempt reports
  the missing tool) and falls back to read-only views of the
  data it can see — never a simulated writable mount.
- Read-only mounts are labelled in Storage Center volumes.
- Format/fsck plans pick `mkfs.<fstype>`/`fsck.<fstype>` only
  when that binary exists on the system; otherwise the plan
  refuses with the missing tool named.

## Refresh reality

`lsblk`/`/proc/mounts` are snapshots at Refresh time. Hotplug
detection (USB insertion notifications) is handled by KDE/
udisks; Dayo surfaces the resulting mount on Refresh and via
low-space/external-drive warnings, without a polling daemon.
