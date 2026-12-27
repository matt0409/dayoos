# Disk and Partition Management

Dayo uses `udisksctl` (mount/unmount/eject) and `parted`/
`lsblk` for discovery. Partition *creation* belongs to the
installer (Calamares) at install time; post-install, use the
guarded plans below plus your administrator tools.

## Safe operations (executed)

- `dayo-files disk mount <dev>` / `unmount <mountpoint>` /
  `eject <dev>` — via `udisksctl` when present. Without udisks,
  the command refuses with an explanation instead of falling
  back to raw `mount` (which needs root and bypasses policy).

## Guarded plans (never executed by Dayo)

Format and fsck are **designed as plans**: Dayo validates the
target, prints the exact command, and leaves execution to an
administrator terminal (`pkexec`/`sudo`). This is deliberate —
a file manager must never page in `mkfs` against a typing
slip.

### Format plan

`dayo-files disk format-plan <dev> <fstype> <label> --typed <dev> --yes`

Refuses, before anything else, when the device:

- is your **system disk** or an ancestor of `/` (found via the
  device graph of mounted paths),
- is **currently mounted** (any partition/volume match),
- does not exist, or the typed confirmation does not exactly
  match the device path.

Supported fstypes map to the tools present in the image:
`ext4` (mkfs.ext4), `vfat` (mkfs.vfat), `exfat`, `xfs`,
`btrfs`, `swap`. Destructive warnings name the device and the
data loss explicitly.

### fsck plan

`dayo-files disk fsck-plan <dev>` refuses system/mounted
targets and prints the `fsck.<fstype>` command appropriate
for the detected filesystem (run it unmounted, from rescue
media for the root filesystem).

## What Dayo never does

Never auto-formats, never formats the system disk, never
"repairs" a mounted filesystem, and never hides the command
behind a friendly button.
