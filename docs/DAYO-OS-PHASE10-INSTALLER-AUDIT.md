# Dayo OS Phase 10 — Installer Audit (pre-implementation inspection)

Date: 2026-12-27 · Base: `f799d37` (PR #5) + Phase 9 work on this branch.

## Verified facts (from the tree, not assumptions)

- **Distribution/kernel:** Debian 13 "trixie" default (Ubuntu 26.04
  resolute spike). ISO kernel `linux-image-amd64`; debootstrap
  `--variant=minbase`, components `main contrib nonfree nonfree-firmware`
  (Debian) / `main restricted universe multiverse` (Ubuntu).
- **ISO build:** `build/build.sh` → packages list → chroot hooks →
  `mksquashfs` rootfs to `LiveOS/squashfs.img` on the ISO tree →
  kernel/initrd + GRUB config (`build/iso/grub.cfg`) → hybrid ISO via
  `build-iso.sh`/`make-iso.sh`. UEFI boot: `shim-signed` +
  `grub-efi-amd64-signed`; BIOS boot: `grub-pc`. Bootloader is therefore
  **GRUB + signed shim on UEFI, GRUB (i386-pc) on BIOS**.
- **Installer:** Calamares is in both package lists and a local config
  ships in `packages/dayoos-live/etc/calamares/` (branding `dayoos`,
  welcome/locale/keyboard/partition/users/summary shown;
  partition/mount/users/displaymanager/networkcfg/hwclock/
  services-systemd/machineid/fstab/locale/keyboard/bootloader/
  shellprocess/umount executed). `shellprocess` removes the
  passwordless `liveuser` inside the target before unmount (Phase 6/8
  work) — verified by `packages/dayoos-live/tests`.
- **Phase 6 recovery:** `dayo-backup` CLI + `dayo-backup-manager` GUI
  (Borg/rsync, SHA-256 manifests, verify-by-default restore) ship in the
  ISO; recovery integration must point at these, not reinvent restore.
- **Phase 9 reuse:** `dayoos-devices` already detects storage disks,
  batteries, RAM and firmware-relevant hardware unprivileged; the
  installer preflight reuses that layer (plus lsblk/parted data for
  partition tables).
- **Partitioning tools in current lists:** `calamares` only. `parted`,
  `dosfstools` (mkfs.vfat for the ESP), `btrfs-progs` (mkfs.btrfs) and an
  explicit `e2fsprogs` are **missing** — Calamares may pull some via
  Depends, but Phase 10 adds them explicitly (all `main` on both
  distros) because the installer must not offer filesystems whose
  creation tools are absent.

## Critical gap found (fixed in Phase 10)

The shipped exec sequence never copies the operating system: there is no
`unpackfs` step (and no `unpackfs.conf`) to unpack
`LiveOS/squashfs.img` into the target. Partitioning, users and bootloader
were configured, but the target would have received configuration without
the OS payload. Phase 10 adds `unpackfs` (squashfs via the standard
Calamares module — the distribution-supported approach for a squashfs
live image; the target is not a bitwise copy of the running live rootfs,
it is the unpacked image with per-install configuration applied by the
following modules) and a `finished` step.

Secondary findings fixed at the same time:
- `partition.conf` offered `xfs` although no xfs tooling is shipped →
  removed; offered filesystems become exactly `ext4`, `btrfs` (toolsNow
  added), swap handled by `userSwapChoices`.
- No `biosMountPoint` for legacy-BIOS GRUB installs → added (`/boot`).

## Architecture decision (recorded)

Calamares remains the installation engine (partitioning execution,
filesystem creation, unpack, users, bootloader, fstab) because it is the
distribution-supported mechanism and already integrated/tested. Phase 10
adds `dayoos-installer` around it — preflight checks, disk inventory,
deterministic partition *planning/validation* with hard safety rules
(presentation + validation only; Calamares executes after its own
confirmations), target verification, recovery guidance, and a live-session
launcher — rather than writing a second, competing partitioner. This
avoids two destructive tools fighting over one disk and keeps exactly one
audited execution path.

## Safety invariants carried into implementation

Exact target disk shown; full plan shown before anything runs; explicit
confirmation before launching the (destructive-capable) installer;
live-media disk detected and excluded from plans; unsupported filesystems
refused by the validator; passwords never handled/logged by Dayo code
(Calamares users module + passwordRequirements own them); every
destructive execution is structured-argv via Calamares/pkexec.
