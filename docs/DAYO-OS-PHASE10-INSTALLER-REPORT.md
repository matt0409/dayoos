# Dayo OS Phase 10 — Native Installer & Partition Manager: Completion Report

**Date:** 2026-12-27 · **Branch:** `arena/3488905e-dayoos` ·
**Base:** Phase 9 commit `eccc4f4` (PR #6 pending merge at time of writing) on `f799d37` (PR #5 merge) ·
**Audit:** `docs/DAYO-OS-PHASE10-INSTALLER-AUDIT.md`
**Status:** Implemented and unit/CLI-verified in the sandbox. No install
has been executed on a VM or physical machine yet — see §9/§10.

## 1. Installer features implemented

`dayoos-installer` (engine, `dayo-install` CLI, `dayo-installer` Qt GUI,
desktop entry "Install Dayo OS") around the shipped **Calamares** engine:

- **Welcome/preflight screen** — system checks (firmware mode + Secure
  Boot state when readable, architecture, RAM ≥2 GiB, target disks,
  battery warnings, live-media protection, installer availability)
  before any choice; language/region/keyboard/users/time-zone are
  Calamares' locale/keyboard/users modules (configured, shipped).
- **Try vs install distinction** — the launcher only exists to install;
  the live session remains fully usable until launch, and the GUI/CLI
  say so. Calamares `finished` step offers restart/continue.
- **Disk inventory** — lsblk JSON (model, size, transport, partitions
  with fstype/parttype/mountpoints/ESP detection), sysfs fallback,
  existing-OS hints (Windows bootmgfw on mounted ESP, Linux ESP
  entries, NTFS hints — labelled hints).
- **Partition plans + validation** — erase (GPT: ESP reuse-or-create
  512 MiB, BIOS boot 1 MiB on BIOS, root, optional /home split, swap
  file/partition/none) and alongside (measured free space only, ESP
  reuse, preserves partitions, explicit no-dual-boot-guarantee
  warnings). Strict validator: sizes/totals, single root at `/`,
  unique mountpoints, ESP rules per firmware, supported filesystems
  only, live-media disk refused.
- **Launch** — disk-specific confirmation in GUI/CLI, then
  `pkexec calamares` (or direct when root); Calamares re-confirms
  before executing. Progress/logs are Calamares' real stage output.
- **Post-install verification** — `verify --target`: kernel/initrd,
  grub.cfg, EFI entries, fstab root entry, regular user present,
  `liveuser` absent (password hashes never read).
- **Recovery** — full printed procedure integrated with Phase 6
  (`dayo-backup-manager`/`dayo-backup` restore-first guidance), GRUB
  repair, `dracut -f` initramfs rebuild, fsck discipline, interrupted
  install and password reset paths; honest "overwritten data cannot be
  recovered".

## 2. Files created / modified

Created: `packages/dayoos-installer/` (engine, `__init__`, CLI, GUI,
15 tests, `debian/`, desktop entry, SVG icon, shipped guide);
`docs/INSTALLER.md`, `docs/DAYO-OS-PHASE10-INSTALLER-AUDIT.md`, this report.
Modified: Calamares config in `packages/dayoos-live/etc/calamares/`
(new `modules/unpackfs.conf`, `unpackfs`+`finished` in settings
sequence, `biosMountPoint`, xfs removed from offered filesystems) and
its tests (7→10); both ISO package lists (+`dayoos-installer`,
`parted`, `dosfstools`, `btrfs-progs`, `e2fsprogs`); `build/build.sh`
strip-regex; CI test step; architecture plan note.

**Critical audit fix:** the previously shipped exec sequence never
copied the OS (no unpack step existed). `unpackfs` now unpacks
`LiveOS/squashfs.img` into the target before users/bootloader steps —
covered by a new structural test.

## 3. Partitioning technology used

Calamares (KPMcore/libparted) executes partitioning; `parted`,
`dosfstools`, `btrfs-progs`, `e2fsprogs` now ship explicitly. Dayo's
own code only inventories (lsblk/sysfs), plans and validates — by
design, one audited destructive path (audit doc records the decision).

## 4. Supported filesystems

ext4 and Btrfs for root/home (creation tools shipped), swap (file or
partition), vfat for the ESP. xfs was removed from the offer until/if
xfsprogs ships. The planner/validator reject anything else.

## 5. Bootloader integration

GRUB + signed shim (UEFI) / GRUB i386-pc (BIOS) — matching the ISO's
own boot chain (`shim-signed`, `grub-efi-amd64-signed`, `grub-pc` in
both lists). Calamares `bootloader` module (efibootmgr on UEFI,
`biosMountPoint: /boot` now configured) adds the Dayo entry without
removing other systems' EFI entries; recovery procedure documented.

## 6. Installation methods

Automatic erase; alongside into measured free space (existing OS
preserved by plan, dual-boot explicitly not guaranteed without testing
the exact configuration); manual partitioning inside Calamares'
manual mode. All require: exact-disk display, full plan preview,
explicit confirmation, then Calamares' own confirmation.

## 7. Recovery features

As §1: printed procedure + Backup Manager launch from GUI/CLI
(Phase 6), bootloader repair, initramfs rebuild, fsck, interrupted
install handling, chroot password reset (physical-access only).

## 8. ISO integration status

Wired, **not rebuilt/booted here** (no Docker/debootstrap/xorriso/QEMU
in sandbox; GitHub Actions still disabled account-side): package +
tools in both lists, Calamares config fixed and shipped via
`dayoos-live`, `build.sh` updated. Live-session entry point is the
"Install Dayo OS" desktop entry; Calamares also ships its own.

## 9. Test results

- **Installer engine: 15/15** — stub lsblk inventory (ESP/Windows hints,
  live-media exclusion), preflight, deterministic erase/alongside plan
  math (UEFI ESP reuse, BIOS boot, swap sizing, home split), planner
  guards (live disk, xfs, unmeasured/insufficient space), validator
  error cases, target verification (full pass; liveuser + missing-grub
  failures), launch argv against stub `calamares`/`pkexec` incl.
  confirmation-refusal and missing-binary refusal, Phase 6 recovery
  text, battery warning.
- **Calamares config: 10/10** (incl. new unpackfs/finished/filesystem/
  tools invariants). **Regression:** devices 20, appcenter 18, compat
  18, backup 25 — **106 tests total, all passing**.
- **CLI smoke (real sandbox):** preflight correct (BIOS container,
  calamares/nmcli honestly warned absent), real `vda` disk inventoried,
  BIOS erase plan preview valid, unconfirmed launch refused (exit 1).
- GUI compile-checked + symbol-audited (no PyQt6 in sandbox).

## 10. UEFI and BIOS support status

Config-level: UEFI (shim-signed GRUB, ESP rules, autoLogin off,
efibootmgr) and BIOS (`biosMountPoint`, grub-pc) both configured and
planner-supported. **Runtime-unverified:** no UEFI or BIOS install,
boot, or dual-boot has been executed yet. Required next: QEMU installs
(both modes, erase + alongside with a Windows/Linux victim disk),
first-boot and `verify` pass, then physical hardware.

## 11. Known limitations

1. No real installs yet (above) — the top remaining risk, including
   whether Calamares' global-default modules behave identically on
   Debian vs Ubuntu bases.
2. Existing-OS detection is hint-based; unmounted systems can't be
   identified with certainty.
3. Alongside free space must be measured by the user/tooling input;
   automatic unallocated-space measurement is not claimed.
4. arm64 installs unverified (amd64-named lists).
5. GUI runtime unverified; manual-mode partitioning lives in
   Calamares (planner validates erase/alongside only).

## 12. GitHub branch and commit IDs

Branch `arena/3488905e-dayoos`, base `eccc4f4` (Phase 9), itself on PR #5 merge `f799d37`. Phase 10 commit ID: recorded in the
accompanying PR (this report is committed with the code it describes).

## 13. Recommended next phase

Execute the deferred verification pass (the same host capability that
unlocks Phases 7–9 verification): build both ISOs, QEMU UEFI+BIOS
installs, first boot, Device Manager vs ground truth, one real driver
transaction, record first compatibility-database evidence — then
Phase 11 per plan, subject to approval. Phase 11 does not start here.
