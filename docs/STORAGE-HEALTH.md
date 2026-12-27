# Dayo Storage Health

The Storage view (`dayo-maintenance storage`, Kernel &
Storage tab) combines Device Manager inventory, per-mount
usage, SMART (where available), TRIM capability, and
mount-config diagnostics. It is **read-only analysis plus
guidance** — destructive repair is never automated.

## What you see

- Devices and their `smart` sub-state from Device Manager
  (`available`, health result) — `not_supported` when
  smartctl is absent or the disk is behind RAID/USB bridges
  that hide SMART.
- Filesystem rows (`use_percent` per `/dev` mount) feeding
  the Health Center storage check and low-disk recovery.
- Error classification: SMART FAIL → `hardware-failure`
  (critical: back up, replace drive — not a filesystem
  problem); SMART pre-fail attributes → `hardware-warning`.
- Mount diagnostics: `/etc/fstab` entries whose mountpoint
  no longer exists.
- TRIM plan (below) and step-by-step repair guidance.

## TRIM

Detection: the kernel queue's `discard_max_bytes` (>0 means
the device advertises discard) **and** `fstrim` present.
Only then is a plan offered:

```
fstrim --verbose <device>
systemctl enable --now fstrim.timer      # util-linux weekly TRIM
```

TRIM is enabled by you, on supported devices only; the
weekly `fstrim.timer` is the supported distribution
mechanism. `dayo-maintenance storage` reports
`trim.supported: false` with the reason otherwise.

## Repair guidance (never auto-executed)

1. Back up first (Backup Manager, verified).
2. `lsblk -f` to identify the filesystem/device.
3. Unmount non-root filesystems before any check. **Never
   run e2fsck on a mounted filesystem.**
4. ext4: `e2fsck -n <device>` is a read-only report; only
   unmounted + backed-up devices get a repairing `e2fsck`.
5. Root filesystem: boot a Dayo recovery entry or the live
   ISO, then check the unmounted root.
6. Btrfs: `btrfs scrub start -B <mountpoint>` read-verifies
   and repairs from redundancy.
7. Persistent I/O errors = failing hardware. Replace the
   drive; software cannot repair physical damage.

## Distinguishing filesystem errors from hardware failure

| Evidence | Likely cause |
|---|---|
| SMART FAIL / pre-fail attributes, I/O errors across filesystems | drive/hardware — replace |
| ext4 errors on one mount, SMART healthy | filesystem — check unmounted |
| Btrfs device errors / checksum errors | failing device (scrub confirms) |
| Errors vanish after cable/port change | connection — reseat/replace cable |

## Limitations

- SMART applies to directly-attached SATA/NVMe; RAID and
  some USB enclosures hide it (reported, not guessed).
- `e2fsck`/`btrfs` tools must be installed (they are part
  of the base system where supported); Dayo does not run
  them for you.
