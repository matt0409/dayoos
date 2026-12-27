# DAYO OS — Phase 7 Report (Dual-Base Spike) + Phase 8 Installer Items

**Date:** 2026-12-27  
**Approved by owner:** all four architecture decisions in
`docs/DAYO-OS-ARCHITECTURE-PLAN.md` §6 (2026-12-27, “All approve please”).
**Scope this turn:** Phase 7 dual-base *infrastructure* (the spike harness)
and the Phase 8 installer-completeness items that are pure configuration
(Calamares config, `liveuser` removal, update/monitor packages, Flathub
remote). The Phase 7 exit gate — building an Ubuntu-based ISO and booting it
in a VM — **has not been executed in this sandbox** (no Docker/QEMU/network
to the distro archives, GitHub Actions disabled on the owner account), so the
default base deliberately remains Debian 13. Nothing here claims an Ubuntu
ISO exists or boots.

---

## 1. What was implemented

### Dual-base build (Phase 7 harness)
- `build-iso.sh`: `DISTRO=debian|ubuntu` (default debian) selects builder
  base image (`debian:trixie` / `ubuntu:26.04`) and passes
  `DAYOOS_DISTRO` into the build; builder image tag is per-distro.
- `build/Dockerfile`: `ARG BASE_IMAGE=debian:trixie`.
- `build/build.sh`: distro case sets `SUITE` (trixie/resolute), `MIRROR`
  (deb.debian.org/archive.ubuntu.com), `COMPONENTS`
  (main contrib nonfree nonfree-firmware / main restricted universe
  multiverse); debootstrap now passes `--components` explicitly (previously
  implicit defaults could miss nonfree firmware pockets); package list is
  `build/packages.${SUITE}.list`; Ubuntu kernel name mapped
  (`linux-image-amd64` → `linux-image-generic`) in both the package list
  path and snapshot meta-package `Depends:` (snapshot-only sed; repo files
  untouched). Existing arm64 substitutions continue to work for both distros
  (verified by simulation, §3).
- `build/packages.list` renamed to `build/packages.trixie.list` (contents
  preserved) and `build/packages.resolute.list` created as a candidate
  Ubuntu list derived from it (kernel/firmware name adaptations only,
  header warns every name must pass the checker).
- `tools/check-distro-packages.sh`: verifies every non-meta package in a
  suite list against the archive visible in the current container
  (`apt-cache policy`, candidate versions printed, non-zero exit on any
  missing). New CI job `distro-package-check` runs it in
  `debian:trixie` and `ubuntu:26.04` containers.

### Installer completeness (Phase 8 configuration items)
- **Calamares configuration shipped** in `dayoos-live`
  (`packages/dayoos-live/etc/calamares/`): settings sequence
  (welcome→locale→keyboard→partition→users→summary; exec …→bootloader→
  shellprocess→umount), module configs (welcome requirements advisory-only,
  locale Asia/Manila, keyboards incl. `ph`, partition with ext4 default and
  explicit btrfs choice, users with sudo group + 8-char minimum, sddm,
  NetworkManager, GRUB via efibootmgr) and a minimal `dayoos` branding
  component. Wired via new `packages/dayoos-live/debian/install`.
- **`liveuser` removal:** `shellprocess` runs
  `/usr/lib/dayoos/remove-liveuser.sh` chrooted in the target near the end
  of installation — deletes `/etc/sudoers.d/liveuser`, `userdel -r liveuser`
  (idempotent/best-effort), removes the home dir. The installed system now
  gets only the installer-created account.
- **Update/monitor stack:** `plasma-discover` (apt/Flatpak updates & apps)
  and `plasma-systemmonitor` added to both distro lists; hook
  `build/hooks/70-flatpak-remote.sh` configures the Flathub system remote.
- **Browser track frozen:** `dayo-os/README.md` records the owner-approved
  frozen-prototype status; no web code changed, nothing deleted.

### Policy
- `docs/DAYOOS-POLICY-AUDIT.md`: firmware component audit (Debian
  nonfree-firmware vs Ubuntu restricted), detect/user-install decision for
  GAPPS/WineHQ/Steam/libhoudini/macOS apps (none bundled), trademark notes,
  pre-release legal-review checklist.

## 2. Files created / modified

Created: `build/packages.resolute.list`, `build/hooks/70-flatpak-remote.sh`,
`tools/check-distro-packages.sh`,
`packages/dayoos-live/etc/calamares/` (settings + 8 module configs +
branding), `packages/dayoos-live/usr/lib/dayoos/remove-liveuser.sh`,
`packages/dayoos-live/debian/install`,
`packages/dayoos-live/tests/test_installer_config.py`,
`docs/DAYOOS-POLICY-AUDIT.md`, this report.
Renamed: `build/packages.list` → `build/packages.trixie.list`.
Modified: `build-iso.sh`, `build/Dockerfile`, `build/build.sh`,
`.github/workflows/build-iso.yml` (distro check job + installer tests in
`backup-tests`), `docs/BUILD.md`, `docs/DAYO-OS-ARCHITECTURE-PLAN.md`
(approvals recorded), `README.md`, `dayo-os/README.md` (freeze marker).
Removed: nothing.

## 3. Tests performed

| Check | Result |
|---|---|
| Installer-config suite (`packages/dayoos-live/tests`, 7 tests: YAML parse of all configs, sequence/branding, shellprocess→shipped script, removal script content, users sudo/no-autologin, list parity) | ✅ 7 OK (PyYAML installed sandbox-only for the run; CI installs `python3-yaml`) |
| Backup engine suite (regression) | ✅ 25 OK |
| Web server suite (regression) | ✅ 126 pass / 0 fail |
| Package-selection simulation for distro×arch (`debian/ubuntu × amd64/arm64` through build.sh’s sed chain) | ✅ Kernel/EFI names resolve sensibly in all 4 combos (generic kernel meta on Ubuntu arm64; microcode/firmware dropped on arm64) |
| `check-distro-packages.sh` smoke | ⚠️ Script runs and reports correctly; in this sandbox every package reports “no candidate” because apt lists are empty and archive network is blocked — **not** evidence about the real archives. The CI container job is the authoritative check |
| `bash -n` (build scripts, hook, removal script) | ✅ Pass |
| ISO build (either distro) / VM boot (live, install, recovery entry) | ❌ Not executed — no Docker/QEMU/archive network in sandbox; Actions disabled. **Not claimed** |

## 4. Known limitations / remaining verification

1. **Phase 7 exit gate still open:** run `DISTRO=ubuntu ./build-iso.sh` on a
   Docker host (or re-enabled Actions), confirm
   `tools/check-distro-packages.sh resolute --update` is clean in
   `ubuntu:26.04`, boot the ISO in QEMU (live, install, recovery), and run
   Backup Manager + installer end-to-end (incl. verifying `liveuser` is gone
   from the installed target). Default base flips only after that.
2. Calamares configs are validated for YAML/structure only; module-key
   semantics (esp. `bootloader.conf`, branding component) need a real
   installer run — unverified module keys are ignored by Calamares rather
   than fatal in most cases, but the VM run is the proof.
3. Ubuntu candidate list names (dracut, live-tools, firmware-* pockets,
   plasma-discover in universe…) are best-effort until the container check
   runs against the live 26.04 archive.
4. `dayoos-live` payload install via `dh_install` follows the same pattern
   as `dayoos-backup`; the `.deb` build itself happens in the builder
   container (debhelper unavailable here) — first ISO build will confirm.
5. arm64 follows amd64 focus per direction (x86_64 first); Ubuntu arm64
   parity is simulated, not built.

## 5. Classification

| Feature | Classification |
|---|---|
| Dual-base build parameterisation (debian/ubuntu, suite/mirror/components) | ✅ Implemented (simulation-tested; ISO build pending gate) |
| Per-distro package lists + archive checker + CI check job | ⚠️ Partially implemented — checker/CI implemented; authoritative archive run pending |
| Calamares configuration shipped in `dayoos-live` | ⚠️ Partially implemented — config complete & unit-tested; real install run pending |
| `liveuser` removal on install (shellprocess) | ⚠️ Partially implemented — script + wiring unit-tested; installed-target verification pending |
| Update/monitor packages + Flathub remote hook | ✅ Implemented (package names subject to checker) |
| Browser track freeze | ✅ Implemented (marker; code preserved untouched) |
| Firmware/proprietary policy | ✅ Implemented (audit doc; pre-release legal re-check still required) |
| Ubuntu-based ISO build & VM boot | ❌ Not implemented in this environment (gate defined; not claimed) |
| Default-base switch to Ubuntu | ⏸ Blocked on the gate above (by design) |

**Next (Phase 8 remainder / Phase 9):** execute the Docker/VM gate, then
proceed to the Universal Compatibility Manager core. Phases 9+ not started.
