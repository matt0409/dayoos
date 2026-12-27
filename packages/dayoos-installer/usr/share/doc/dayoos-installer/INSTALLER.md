# Installing Dayo OS — User Guide

Dayo OS installs with **Calamares**, the distribution installer. The
**Install Dayo OS** launcher (live-session desktop entry,
`dayo-installer` GUI / `dayo-install` CLI) is the safety layer in front
of it: it checks your hardware, shows detected disks, computes a
partition *plan* you can inspect, and only then launches Calamares —
which asks again before erasing or partitioning anything. Nothing is
erased by opening the launcher.

## Before you start

- **Back up anything you need.** Installation can erase the target disk.
  Use the Dayo Backup Manager for a verified restore point first.
- Connect AC power on laptops (the checks warn on low battery).
- You need a disk with at least **8 GiB** free (the installer also
  checks RAM: 2 GiB minimum recommended).
- The install USB/media itself can never be selected as the target —
  it is detected and excluded.

## The launcher (checks → plan → install)

1. **Welcome + system checks** — boot mode (UEFI/BIOS, Secure Boot
   state when readable), architecture, RAM, disks, battery, installer
   availability. Failing checks are shown before you choose anything.
2. **Destination** — pick a non-live disk. Existing partitions and
   detected operating systems (from partition types/filesystems, and
   Windows/Linux boot entries on a *mounted* ESP) are listed as hints.
3. **Installation type**
   - *Erase whole disk (automatic)* — GPT layout: EFI partition
     (512 MiB, reused if one already exists) or BIOS boot partition,
     optional separate `/home`, swap file (default), partition swap
     (2 GiB–8 GiB by RAM) or none, root = the rest.
   - *Install alongside* — into free space you measure and enter
     (GiB). Existing partitions are preserved by the plan; the ESP is
     shared when present. Dayo refuses to guess free space and never
     guarantees dual-boot without testing your exact setup. Back up
     first, always.
4. **Plan preview + validation** — every partition, size, filesystem,
   mountpoint and flag is shown and machine-validated (sizes, totals,
   mountpoint uniqueness, ESP rules per firmware, supported
   filesystems).
5. **Launch installer** — explicit confirmation naming the exact disk,
   elevation via pkexec, then Calamares runs: language/region, keyboard
   layout, partitioning (its own erase/alongside/manual flows),
   user account (username, display name, hostname, strong password;
   autologin off by default), time zone, summary, *Install*. The
   passwordless live user is removed from the installed system.
6. **Progress** — Calamares shows real stages (partitioning, unpacking
   the system image, configuring users/bootloader). Its log view never
   contains your password.
7. **Finished** — restart (remove the install media) or continue in the
   live session. Verify an installation any time with
   `dayo-install verify --target /mnt` from live media.

## Filesystems offered

Only what the ISO ships tools for: **ext4** and **Btrfs** root/home,
**swap** (file or partition), **vfat** for the EFI system partition.
Unsupported options are not presented.

## UEFI and BIOS

Both are supported by the same build: GRUB + signed shim on UEFI,
GRUB (i386-pc) on legacy BIOS (`/boot` mount configured). The signed
shim path is used on Secure-Boot systems. Existing EFI entries of
other systems are not removed by Dayo tooling; Calamares adds the Dayo
entry.

## Recovery & repair

`dayo-install recovery` (and the GUI button) prints the full procedure:
restore from a Dayo Backup first when available, GRUB repair via
chroot + `grub-install`/`update-grub`, initramfs rebuild (`dracut -f`;
`update-initramfs -u` if present), `fsck` on unmounted partitions,
what to do after an interrupted install, and password reset via chroot
with physical access. Data already overwritten cannot be recovered —
that is stated in the tool, not hidden.

## CLI reference

```
dayo-install preflight
dayo-install disks
dayo-install plan --disk sda [--mode erase|alongside --free-bytes N] \
  [--firmware auto|uefi|bios] [--fs ext4|btrfs] [--swap file|partition|none] \
  [--separate-home]
dayo-install verify --target /mnt
dayo-install recovery
dayo-install backup-tool
dayo-install launch [--yes --i-understand-disks-can-be-erased]
sudo dayo-install launch        # or pkexec dayo-install launch
```

## Known limitations (v1)

- Verification to date: unit tests (synthetic disks, stub tools,
  deterministic plans) + CLI smoke on the dev container. No install has
  been executed on a VM or physical machine yet — that is the required
  next step before trusting dual-boot or BIOS paths (see the Phase 10
  report). Calamares module semantics were validated structurally
  (YAML + sequence invariants), pending a real run.
- Existing-OS detection is hint-based (partition/filesystem types and
  mounted-ESP contents); unmounted systems are labelled as hints, not
  certainties.
- arm64 installs are flagged unverified: shipped package lists are
  amd64-named.
- Manual partitioning beyond erase/alongside happens inside
  Calamares' manual mode; the planner validates erase/alongside plans.
