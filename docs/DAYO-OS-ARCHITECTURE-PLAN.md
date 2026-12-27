# Dayo OS — Master Architecture Direction & Ubuntu Migration Plan

**Status:** Assessment complete; **owner approvals granted 2026-12-27**
("All approve please") for all four decisions in §6. Phase 7 dual-base
infrastructure and Phase 8 installer configuration are implemented
(code-complete; ISO build + VM boot gates still pending — see
`docs/DAYO-OS-PHASE7-REPORT.md`). The default base remains Debian until
that gate passes.
**Date:** 2026-12-27 · **Branch/PR:** `arena/3488905e-dayoos` / PR #3

This document records the inspection required before any new implementation
phase: actual OS base, completed native features, web-only prototypes that
need native migration, missing dependencies, architectural changes, and a
phased plan. Current shipped base remains **Debian 13** until approval.

---

## 1. Repository inspection (2026-12-27)

### 1.1 Native ISO track (the real OS)

| Component | State |
|---|---|
| Builder | `build-iso.sh` + Docker (`build/Dockerfile`, `debian:trixie`), `build/build.sh` (debootstrap → `packages.list` → chroot hooks → zstd squashfs → hybrid ISO) |
| Boot | GRUB + Debian signed shim (UEFI Secure Boot), El Torito BIOS on amd64, dracut initrd |
| Desktop | KDE Plasma + sddm (`plasma-desktop`, Dolphin, Konsole…), NetworkManager, PipeWire, fwupd, Flatpak (package present) |
| Installer | `calamares` + `live-boot`/`live-config` packages installed — **but no Calamares configuration exists anywhere in the repo** (no `/etc/calamares` settings/modules/slideshow). Installer behaviour is currently whatever package defaults do. ⚠️ |
| Live user | Hook `10-locale.sh` creates `liveuser` with `NOPASSWD:ALL` sudo. **No hook removes `liveuser` on install.** If Calamares copies the live rootfs, the installed system may inherit a passwordless-sudo account. ⚠️ Security-relevant gap on *any* base. |
| Branding | `branding/` contains only a README describing intended assets (GRUB theme, wallpaper, logo) — no actual assets yet; build tolerates absence |
| Meta-packages | `dayoos-base`, `dayoos-desktop`, `dayoos-live` (dependency shells, debhelper 13) |
| Recovery | `dayoos.mode=recovery` console service + GRUB entry (Phase 6); `try`/`install` modes are not consumed by any in-repo logic |
| **Backup & Recovery** | Phase 6 native engine/CLI/GUI/systemd/recovery (`packages/dayoos-backup`, commit `1350766`); 25 tests pass; **ISO build + VM boot not yet executed** (no Docker/QEMU in sandbox; GitHub Actions disabled on the owner account) |
| CI | `.github/workflows/build-iso.yml`: ISO builds (amd64+arm64), `backup-tests`, source zip, release-on-tag |

### 1.2 Browser Web OS track (Phases 1–5, prototype/reference)

`dayo-os-build/` fragments (8,574 lines of JS) assembled into
`dayo-os/index.html`, plus `dayo-os/server/` (1,349-line zero-dependency Node
server: accounts, sessions, TOTP, encrypted storage). This track is a
**working prototype of concepts**, not an OS component, and is not part of
the ISO (`packages.list` has no dayo-os-web package). It must not be extended
with browser-only “system” features under the new direction.

### 1.3 Completed native features vs gaps

**Complete as code (VM verification pending where noted):** ISO build
pipeline, live session definition, KDE desktop package set, Secure Boot
boot chain, integrity manifesting (`LiveOS/reset.sha256`), `tools/verify-iso.sh`,
Phase 6 Backup & Recovery.

**Missing on the native track today:** Calamares configuration, `liveuser`
removal on install, branding assets, update manager GUI (`plasma-discover`
absent), Flatpak remote (Flathub) configuration, firewall GUI/state
(`ufw`/`gufw` absent), any compatibility runtime (Wine/Proton/Waydroid/Darling),
native Security Center, packaged App Center beyond the desktop’s defaults,
VM/hardware test evidence for the ISO itself.

---

## 2. Foundation assessment: stay on Debian 13 or migrate to Ubuntu LTS?

### 2.1 Facts (verified Dec 2026)

- Current LTS is **Ubuntu 26.04 LTS “Resolute Raccoon”** (released Apr 2026;
  26.04.1 Aug 2026), standard security maintenance to **May 2031**, ESM after
  that. Ubuntu 24.04 LTS standard support runs to **May 2029**. [1](https://ubuntu.com/about/release-cycle) [3](https://documentation.ubuntu.com/release-notes/26.04/)
- Dayo’s current **Debian 13 (Trixie)** receives security support into the
  early 2030s via Debian LTS — a comparable runway.
- **Waydroid:** now in the standard Ubuntu 26.04 archive; Debian 13 has it in
  **backports**; older releases use Waydroid’s third-party repo. Waydroid
  requires a **Wayland session**, kernel **binder/ashmem** support, runs via
  LXC + `waydroid-container.service`, and does not work well on NVIDIA
  proprietary graphics. [3](https://docs.waydro.id/usage/install-on-desktops)
- **Darling** (macOS): revived upstream in 2026 (preview 0.1.20260608, GPLv3);
  many CLI tools work, GUI/AppKit support is explicitly partial and
  experimental; per-user prefixes (`~/.darling`) with overlayfs limitations.
  Research track only — never a promised runtime. [2](https://github.com/darlinghq/darling)
- **Wine/Proton:** WineHQ ships both Ubuntu and Debian packages; Proton is
  used via Steam/umu. Either base can host a Windows runtime; Ubuntu is
  Steam’s primary target.

### 2.2 Migration requirements (Debian 13 → Ubuntu 26.04 LTS)

| Area | Current (Debian) | Migration work |
|---|---|---|
| Builder | `FROM debian:trixie`, debootstrap `trixie`, `deb.debian.org` | Builder `FROM ubuntu:26.04`; `SUITE=resolute`; mirrors `archive.ubuntu.com/ubuntu` + `security.ubuntu.com`; components `main restricted universe multiverse`; parameterise — do not hard-switch |
| Kernel | `linux-image-amd64` (meta) | `linux-image-generic` (+ HWE decision); verify binder config in the chosen kernel for Waydroid |
| Boot | Debian signed shim/GRUB names | Ubuntu `shim-signed`/`grub-efi-*-signed` (Canonical chain, same Microsoft-signed model); `make-iso.sh` extraction logic is name-generic and should carry over |
| Live initrd | dracut | Ubuntu default `initramfs-tools`; `live-boot` supports both — verify in spike (dracut exists in Ubuntu universe as an alternative) |
| Package list | One flat `packages.list` (~90 pkgs) | Per-distro lists (`packages.trixie.list`, `packages.resolute.list`) generated with `apt-cache policy` evidence per package (pocket/component/license). Firmware/microcode sit in `restricted`/`multiverse` on Ubuntu — redistribution-licence audit needed (same class of issue as Debian nonfree) |
| Installer | Calamares package, **no config** | Must be fixed on whichever base: ship `/etc/calamares` config, remove `liveuser`, set the real user/sudo policy (see §4 Phase 8) |
| Meta-packages | Debian `Depends:` (e.g. `linux-image-amd64`) | Per-distro `Depends` (conditional via separate control files or versioned alternatives); `dayoos-backup` deps (`borgbackup`, `btrfs-progs`, `python3-pyqt6`, `polkitd`) must be re-verified per pocket |
| Trademark | Debian derivative norms | Ubuntu derivative policy: may say “based on Ubuntu”, must not use Ubuntu trademarks or imply Canonical endorsement; remove Ubuntu branding assets |
| Arches | amd64 + arm64 builds exist | User direction targets **x86_64 first**: migrate amd64; keep arm64 on Debian until parity is proven, or pause arm64 explicitly |
| Support model | Debian stable cadence | LTS point releases (26.04.1…) bring HWE kernels — Dayo needs a respin/upgrade policy (Update Manager, §4) |

**Precedent that the combination works:** Ubuntu-base + KDE + Calamares +
live-boot is proven in the wild (Kubuntu uses Calamares; Linux Mint — Ubuntu
based — uses live-boot). Nothing architectural blocks the migration; the work
is packaging verification, installer completion, and licence/trademark care.

**Recommendation:** run the dual-base verification spike (Phase 7 below) on
**Ubuntu 26.04 LTS** (longest runway, Waydroid in-archive), with 24.04 LTS as
fallback if any required package/pocket fails verification. Keep Debian 13
buildable throughout; switch the default only after a VM-booted Ubuntu-based
ISO passes the same checks. ⚠️ **Awaiting your approval.**

---

## 3. Web prototypes → native migration map

Preserve the browser code as reference; re-implement concepts natively.
**Nothing is deleted without approval.**

| Web prototype (Phases 1–5) | Native equivalent | Status |
|---|---|---|
| Desktop / window manager / workspaces | KDE Plasma + KWin (already shipped) | ✅ Native exists |
| Settings app | KDE System Settings (KCMs) | ✅ Native exists |
| File Manager (virtual FS) | Dolphin | ✅ Native exists |
| Personalization / Theme Studio | KDE Look-and-Feel / global themes, Plasma wallpaper | ✅ Native exists (assets TODO) |
| Security Center (broker, events, checks) | New native `dayoos-security`: polkit-protected service reporting real state (updates, firewall via nftables/ufw, SSH, Secure Boot, Dayo Backup encryption), journal-based event view | ❌ To build (Phase 13) |
| Backup app (IndexedDB) | Phase 6 Borg/rsync engine | ✅ Done (code; VM pending) |
| Update app (signed web updates) | apt + Discover (`plasma-discover`) + per-runtime channels | ❌ To build (Phase 8) |
| Accounts/server auth | Local Linux users, PAM, polkit, sddm | ✅ Native exists |
| Apps (Write, Photos, Terminal…) | Native/KDE apps + Flatpak (Linux Runtime) | ✅ Via Linux Runtime |
| Diagnostics / System Monitor | journalctl, `systemd-analyze`, KDE System Monitor (`plasma-systemmonitor`) | ⚠️ Add package + Dayo log views |

## 4. Proposed implementation plan (approval-gated)

**Phase 7 — Foundation verification spike (no default switch).**
Parameterise `build.sh`/`Dockerfile` (`DISTRO`, `SUITE`, mirrors, components),
add per-distro package lists with `apt-cache policy` evidence, teach
meta-packages per-distro `Depends`, build an Ubuntu-26.04-based rootfs + ISO
on a Docker host/CI, boot it in QEMU (live + install), and publish a parity
report (Debian vs Ubuntu: boot, desktop, Backup Manager, recovery entry).
*Exit gate: VM-boot evidence. Only then decide the default base.* ⚠️

**Phase 8 — Installer & update completeness (chosen base).**
Ship Calamares config (branding, modules, user creation), remove `liveuser`
+ its sudoers file on install, add `plasma-discover` + Flatpak/Flathub remote,
add `plasma-systemmonitor`, branding assets (wallpaper/GRUB theme/logo).
Verify install → reboot → desktop → Backup Manager on VM snapshots. ⚠️

**Phase 9 — Universal Compatibility Manager (core).** ✅ Implemented as
`dayoos-compat` (engine/CLI/Qt GUI, detection-first; see
`docs/DAYO-OS-PHASE7-COMPAT-REPORT.md`). Phases 10–12 below are delivered
as v1 modules within it (Linux runtime complete; Wine prefix manager;
Waydroid pre-flight + management; Darling research/identification only),
pending VM/hardware verification.
New native service + GUI shell (`dayo-compat`): per-runtime detection,
install/configure/update, logs and troubleshooting — each runtime isolated
(prefixes under `~/.local/share/dayoos/compat/<runtime>/`, own config/state).
No runtime is enabled by default until its phase verifies it.

**Phase 8 (user numbering) — Universal Application Center.** ✅ Implemented
as `dayoos-appcenter` (engine/CLI/Qt GUI) on top of `dayoos-compat`: real-
source discovery (APT, installed entries, Flatpak), one-at-a-time
confirmation-gated transactions with history, repository manager, and
honest compatibility labels (Verified = ISO-listed + installed only; see
`docs/DAYO-OS-PHASE8-APP-CENTER-REPORT.md`). ISO/VM/GUI verification
pending a capable host.


**Phase 9 (user numbering) — Hardware Drivers & Device Management.** ✅
Implemented as `dayoos-devices` (engine/CLI/Qt GUI): sysfs-first detection
(PCI/USB/network/storage/input/cameras/battery/sensors), NVIDIA options
from the archive via the App Center transaction engine, BlueZ/PipeWire
management, evidence-based compatibility DB (seeded empty), read-only
diagnostics; ISO lists gain pciutils/usbutils/smartmontools/lm-sensors
(see `docs/DAYO-OS-PHASE9-HARDWARE-AUDIT.md` and
`docs/DAYO-OS-PHASE9-DEVICES-REPORT.md`). Physical-hardware/VM
verification pending a capable host.

**Phase 10 (user numbering) — Native Installer & Partition Manager.** ✅
Implemented as `dayoos-installer` (preflight, disk inventory, partition
planner/validator, target verification, recovery) around the shipped
Calamares engine — including the audit-found missing `unpackfs` step that
actually installs OS files, parted/dosfstools/btrfs-progs/e2fsprogs in
both ISO lists, and ext4/btrfs-only filesystem offers (see
`docs/DAYO-OS-PHASE10-INSTALLER-AUDIT.md` and
`docs/DAYO-OS-PHASE10-INSTALLER-REPORT.md`). Real VM/physical installs
pending a capable host.

**Phase 11 (user numbering) — System Updates & Package Management Center.**
✅ Implemented as `dayoos-updates` (engine/CLI/Qt GUI) layered on Phase 8
transactions + Phase 7 runtime detection + Phase 6 backups: policy-based
security classification, settings + user check timer + admin-gated
auto-security service, package center with removal protection,
maintenance/repair, deduplicated notifications (see
`docs/DAYO-OS-PHASE11-UPDATES-AUDIT.md` and
`docs/DAYO-OS-PHASE11-UPDATES-REPORT.md`). Host verification pending.

**Phase 12 (user numbering) — ISO Generation, Boot Testing & Release Engineering.**
Centralized `build/build.conf`; stdlib ISO structural verifier
(`tools/verify-iso.py`, unit-tested against synthetic ISOs); QEMU
boot-test harness with pass/fail/skip semantics; per-build
`release-manifest.json` + build logs; original Dayo boot branding
(GRUB theme, Plymouth splash, desktop wallpaper) generated by
`tools/make_branding.py`; GitHub release publishing gated behind a
manual `publish_release` workflow input (tag pushes never publish).
**No ISO was built or boot-tested in the Phase 12 sandbox** (no Docker,
debootstrap, xorriso, or QEMU); the pipeline is hardened and its
verification tooling tested, with real build/boot/install evidence
deferred to a capable host. Report:
`docs/DAYO-OS-PHASE12-RELEASE-REPORT.md`.

**Phase 13 (user numbering) — System Performance & Optimization.**
Dayo Performance Center (`packages/dayoos-performance`): live
/proc+/sys monitoring reusing Device Manager static info,
systemd-analyze boot analysis, protected startup/service manager,
power-profiles-daemon profiles, rule-based diagnostics,
review-first reversible optimization catalog with Phase 6 backup
integration, safe cache cleanup, and repeatable benchmarks.
No kernel memory settings are auto-changed; no scores invented.
Sandbox baseline + honest limits in
`docs/DAYO-OS-PHASE13-PERFORMANCE-AUDIT.md`; report:
`docs/DAYO-OS-PHASE13-PERFORMANCE-REPORT.md`.

**Phase 14 (user numbering) — Advanced Security, Firewall & Privacy Center.**
Native `packages/dayoos-security`: nftables firewall (single
manager, recorded rollback, lockout acknowledgement), ClamAV
on-demand scan + quarantine (no real-time claims), Flatpak
permission inventory/enforceable network revoke, hash-free
account reporting, LUKS detection/guidance, Secure Boot/module
signing/repo-trust integrity, listening-port/DNS visibility,
redacted logs, Phase 11 security-update reuse, transparent
assessment with no numeric score, deduped notifications, Phase 6
security-config backup. ISO defaults via hook 98. Report:
`docs/DAYO-OS-PHASE14-SECURITY-REPORT.md`.

**Phase 10 — Linux Runtime.** DEB install via existing tools, Flatpak
(Flathub remote + portals), AppImage support libraries (`libfuse`), runtime
health view. *(Mostly package/config work on the shipped desktop.)*

**Phase 11 — Windows Runtime.** Wine (distro or WineHQ — licence/pocket
decision recorded), Proton via Steam/umu detection, per-prefix manager
(create/configure/launch), 32-bit support note, graphics caveats. User
supplies Windows applications; Dayo bundles no proprietary Windows binaries.

**Phase 12 — Android Runtime.** Waydroid module: kernel binder/Wayland/GPU
pre-flight checks in the UI (honest refusals), container service, image init
(**vanilla image by default**; GAPPS strictly user-installed due to Google
licensing), x86_64 first. ARM-APK translation is a documented limitation,
never silently promised.

**Phase 13 — Native Security Center & App Center polish.**
Real-state security dashboard (updates, firewall, encryption-at-rest status
where true, backup status from the Phase 6 engine, journal events);
Discover/Flatpak-based app centre with per-runtime sections labelled by
runtime. Then the **Darling research spike** (VM-only, experimental labelling,
licence review) — a report, not a shipped feature, unless evidence changes.

Throughout: preserve Debian buildability until the Phase 7 gate, keep
components modular (one package per runtime), test on VM snapshots, and never
claim tested/bootable status without executed evidence.

## 5. Missing dependencies inventory

| Need | Package/source | In image today? |
|---|---|---|
| Update/App GUI | `plasma-discover`, `packagekit` | ❌ |
| System monitor | `plasma-systemmonitor` | ❌ |
| Flatpak remote | Flathub configured in hook | ❌ (flatpak pkg only) |
| AppImage | `libfuse2t64` (Ubuntu) / `fuse` (Debian) | ❌ |
| Windows runtime | `wine`/`wine64` (distro) or WineHQ repo; Steam or `umu-launcher`; `winetricks` | ❌ |
| Android runtime | `waydroid` (+archive in 26.04 / backports in Debian 13), `lxc`, kernel binder | ❌ |
| macOS research | Darling (source build, GPLv3) | ❌ (research only) |
| Firewall UI/state | `ufw`/`gufw` or nftables service | ❌ |
| Installer | Calamares **config** (not a package) | ❌ config missing |

## 6. Decisions required from the project owner — APPROVED 2026-12-27

1. ✅ **Approved:** Phase 7 dual-base spike and, later, the default-base switch
   (target: Ubuntu 26.04 LTS, amd64 first). Default flips only after the
   VM gate passes.
2. ✅ **Approved:** Installer ownership: ship Dayo Calamares config +
   `liveuser` removal (Phase 8; implemented in the Phase 7/8 patch).
3. ✅ **Approved:** Browser track frozen as prototype/reference. No deletion;
   no new browser-only system features.
4. ✅ **Approved:** Firmware/redistribution audit + detect/user-install policy
   for GAPPS/WineHQ/Steam (bundle no proprietary payloads beyond distro
   archive components). See `docs/DAYOOS-POLICY-AUDIT.md`.

## 7. Files in this assessment

- Created: `docs/DAYO-OS-ARCHITECTURE-PLAN.md` (this file)
- Modified: `README.md` (architecture status pointer), `docs/BUILD.md`
  (pointer to this plan + dual-base note)
- Removed: none. Foundation: unchanged (Debian 13) pending approval.
- Tests/builds this turn: repository inspection only (no code changed);
  external facts verified against Ubuntu/Waydroid/Darling project sources
  cited inline.

*Next step: your approval of §6 (especially item 1) before Phase 7 begins.*
