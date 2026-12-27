# Dayo OS Phase 12 — Build Architecture Audit (pre-implementation)

Date: 2026-12-27 · Base: `main` @ PR #6 merge `6b146a5` + Phase 11 (`8fb4c1c`).

## Verified current architecture

- **Builder:** `build-iso.sh` → Docker (`build/Dockerfile`, base
  `debian:trixie` or `ubuntu:26.04` via `DISTRO`) → `build/build.sh`:
  snapshot copy → `debootstrap --variant=minbase` (components per distro)
  → local `dayoos-*` meta-package builds (`dpkg-buildpackage`) →
  `apt-get install --no-install-recommends` of `packages.<suite>.list`
  → chroot hooks (`10-locale`, `60-backup`, `70-flatpak-remote`,
  `90-cleanup`, `95-manifest`) → package-list/manifest shipping →
  `mksquashfs` (zstd-19, 1 MiB blocks) → kernel/initrd extract →
  `build/iso/make-iso.sh`.
- **ISO assembly (`make-iso.sh`):** extracts Debian/Ubuntu **signed**
  shim + GRUB EFI binaries from the saved `.deb` pool; builds a FAT EFI
  image (16 MiB) with `EFI/boot/boot{aa,x}64.efi`; also copies them as
  plain ISO files; amd64 legacy-BIOS El Torito image via
  `grub-mkimage i386-pc-eltorito`; payload `LiveOS/reset.sha256`;
  hybrid GPT ISO via `xorriso -as mkisofs -isohybrid-gpt-basdat`
  (+ `-isohybrid-mbr` when BIOS image built). `build.sh` then writes
  `SHA256SUMS` in `out/`. Boot modes present in the artifact design:
  **UEFI (signed shim chain) + BIOS (amd64)**, USB-hybrid.
- **Boot menu (`build/iso/grub.cfg`):** Try (live) / Install (direct) /
  Safe graphics (`nomodeset`) / Recovery console — keyed off
  `dayoos.mode=`; theme hook exists but `branding/grub-theme/` has no
  assets (menu falls back to text). No Plymouth package → `splash`
  currently has no splash program to draw.
- **Versioning:** `VERSION` file (`1.0.0`) drives ISO name
  `dayoos-<VERSION>-<ARCH>.iso` and GRUB `@VERSION@`; VOLID hardcoded
  `DAYOOS` in build.sh; no build id / channel concept in artifacts.
- **Live/install:** live-boot squashfs; Calamares config in
  `dayoos-live` (Phase 10 completed the sequence incl. `unpackfs`);
  Phase 6–11 native apps ship in both lists.
- **CI (`.github/workflows/build-iso.yml`):** ISO matrix (amd64+arm64
  via QEMU emulation), artifact + checksum upload, all package test
  suites, distro package-list verification against real archives,
  source zip, and a **tag-triggered auto-publish release job**
  (Phase 12 changes this to manual approval, §Release policy).
- **Hygiene:** `*.iso`, `out/` gitignored; `90-cleanup` strips caches/
  docs/manpages and logs; `95-manifest` writes dpkg manifest +
  os-release into the image.

## Gaps Phase 12 must close (verified missing)

1. **No centralized build config** — version/volid/build-id/channel
   scattered as literals/env with no single documented source.
2. **No prerequisite checker** — build failures surface deep inside
   Docker/debootstrap instead of up front.
3. **No ISO structural verification** — after `xorriso`, nothing
   parses the artifact back (label, payload presence, EFI binaries,
   checksum file) before upload.
4. **No boot testing** — no QEMU harness at all.
5. **No boot branding** — empty grub-theme dir; no Plymouth.
6. **Release auto-publish on tag** contradicts approval-gated release
   policy required for Phase 12.
7. **Manifests incomplete** — checksum exists; no release-manifest
   JSON (build id, git sha, kernel, suite, sizes), no standalone
   package manifest artifact next to the ISO (in-image one exists).
8. **arm64 honesty** — lists are amd64-named with build-time
   substitutions; README/claims must mark arm64 experimental until a
   VM boot proves it.

## Environment limits (stated plainly)

The development sandbox has **no Docker, debootstrap, xorriso,
mksquashfs or QEMU**, so Phase 12 cannot generate a real ISO here.
Everything executable here (config parsing, ISO parser/verification
against synthetic images, branding generation, prerequisite
reporting) is tested; the actual ISO build + boot/install tests are
scripted harnesses ready for a capable host or re-enabled GitHub
Actions. The Phase 12 report lists deliverable statuses per item
without claiming an artifact that does not exist.
